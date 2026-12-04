#!/usr/bin/env python3
"""Build the audited RK3576 Buildroot RKAIQ for Android 14/Bionic."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdk', type=Path, required=True)
p.add_argument('--rkaiq-source', type=Path, required=True)
p.add_argument('--work', type=Path, required=True)
p.add_argument('--jobs', type=int, default=8)
a = p.parse_args()
sdk, source, work = a.sdk.resolve(), a.rkaiq_source.resolve(), a.work.resolve()
here = Path(__file__).resolve().parent
clang = sdk / 'prebuilts/clang/host/linux-x86/clang-r487747c'
manifest = json.loads((here / 'input-manifest.json').read_text())
work.mkdir(parents=True, exist_ok=True)
src = work / 'src'
fingerprint = hashlib.sha256((here / 'buildroot-android.patch').read_bytes() +
                             (here / 'input-manifest.json').read_bytes()).hexdigest()
marker = work / 'prepared.json'

def run(args, **kwargs):
    print(shlex.join(map(str, args)), flush=True)
    return subprocess.run(list(map(str, args)), check=True, **kwargs)

if marker.exists():
    assert json.loads(marker.read_text()) == {'fingerprint': fingerprint, 'sdk': str(sdk)}, \
        'Inputs changed: select a new --work directory; existing build is retained.'
else:
    assert not src.exists(), 'Incomplete staging: select a new --work directory.'
    # Verify all files before copying or applying patches. No vendor libraries
    # are fetched from the network or supplied by this repository.
    for name, entry in manifest['files'].items():
        path = source / name
        assert path.resolve().is_relative_to(source), name
        assert path.is_file(), 'Missing RKAIQ input: ' + name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256'], 'RKAIQ input differs: ' + name
    for name, entry in manifest['files'].items():
        target = src / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
        target.chmod(entry['mode'])
    run(['patch', '--batch', '--fuzz=0', '-p1', '-i', here / 'buildroot-android.patch'], cwd=src)
    marker.write_text(json.dumps({'fingerprint': fingerprint, 'sdk': str(sdk)}, indent=2))

run([sys.executable, here.parent / 'camera/check-isp-uapi.py', '--android-sdk', sdk,
     '--ported-rkaiq', src, '--require-port-match', '--output', work / 'uapi-report.json'])

# Read the SDK's own compiler invocation, including generated Bionic headers.
# The caller must first bootstrap librkaiq/librkisp with CM5_ISP_BOOTSTRAP=true.
ninja = sdk / 'prebuilts/build-tools/linux-x86/bin/ninja'
target = 'out/target/product/rk3576_cm5/obj/SHARED_LIBRARIES/librkisp_intermediates/LINKED/librkisp.so'
commands = subprocess.check_output([str(ninja), '-f', 'out/combined-rk3576_cm5.ninja',
                                   '-t', 'commands', target], cwd=sdk, text=True).splitlines()
c_command = next(x for x in commands if '/bin/clang ' in x and x.rstrip().endswith('external/camera_engine_rkaiq/c_base/aiq_base.c'))
(work / 'aosp-c-command.txt').write_text(c_command + '\n')
hal_commands = [x for x in commands if '/obj/SHARED_LIBRARIES/librkisp_intermediates/' in x and '/clang' in x]
assert len(hal_commands) == 15, 'Unexpected SDK bridge compilation graph'
(work / 'hal-aosp-commands.txt').write_text('\n'.join(hal_commands) + '\n')
tokens = shlex.split(c_command)
if tokens[:2] == ['/bin/bash', '-c']:
    tokens = shlex.split(tokens[2])
includes = []
i = 0
while i < len(tokens):
    token = tokens[i]
    if token in ('-I', '-isystem'):
        i += 1
        if not tokens[i].startswith('external/camera_engine_rkaiq'):
            includes += [token, str(sdk / tokens[i])]
    elif token.startswith('-I') and not token.startswith('-Iexternal/camera_engine_rkaiq'):
        includes += ['-I' + str(sdk / token[2:])]
    i += 1
compat = work / 'compat/linux'
compat.mkdir(parents=True, exist_ok=True)
header = (sdk / 'kernel-6.1/include/uapi/linux/rk-video-format.h').read_text()
# videodev2.h may already define these public format helpers.
for macro in ('v4l2_fourcc', 'v4l2_fourcc_be'):
    wrapped = []
    active = False
    for line in header.splitlines(keepends=True):
        if line.startswith('#define ' + macro + '('):
            wrapped.append('#ifndef ' + macro + '\n')
            active = True
        wrapped.append(line)
        if active and not line.rstrip().endswith('\\'):
            wrapped.append('#endif\n')
            active = False
    assert not active, 'Unterminated format macro'
    header = ''.join(wrapped)
(compat / 'rk-video-format.h').write_text(header)
platform = ['--target=aarch64-linux-android34', '-nostdlibinc', '-DANDROID', '-DANDROID_OS',
            '-DCMAKE_BUILD_ANDROID=1', '-D__ANDROID_VNDK__', '-D__ANDROID_VENDOR__',
            '-D_GNU_SOURCE', '-fPIC', '-fno-short-enums', '-fno-strict-aliasing']
for executable in ('clang', 'clang++'):
    wrapper = work / ('android-' + executable)
    wrapper.write_text('#!/bin/sh\nexec ' + shlex.join([str(clang / 'bin' / executable)] +
                       platform + includes + ['-I' + str(compat.parent)]) + ' "$@"\n')
    wrapper.chmod(0o755)
crt = sdk / 'out/soong/.intermediates/bionic/libc/crtbegin_so/android_vendor.34_arm64_armv8-a/crtbegin_so.o'
assert crt.is_file(), 'Bootstrap Android dependencies first'
toolchain = work / 'android-aosp.cmake'
toolchain.write_text(f'''# Linux selects the original archive directory; wrappers target Bionic.
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_C_COMPILER "{work / 'android-clang'}")
set(CMAKE_CXX_COMPILER "{work / 'android-clang++'}")
set(CMAKE_AR "{clang / 'bin/llvm-ar'}")
set(CMAKE_STRIP "{clang / 'bin/llvm-strip'}")
set(CMAKE_RANLIB "{clang / 'bin/llvm-ranlib'}")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-nostdlib {crt} -Wl,--no-undefined")
''')
run(['cmake', '-S', src, '-B', work / 'build', '-G', 'Ninja',
     '-DCMAKE_TOOLCHAIN_FILE=' + str(toolchain), '-DCM5_ANDROID_SDK=' + str(sdk),
     '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
     '-DCM5_ANDROID_BIONIC=ON', '-DARCH=aarch64', '-DRKAIQ_TARGET_SOC=rk3576',
     '-DISP_HW_VERSION=-DISP_HW_V39', '-DRKAIQ_BUILD_BINARY_IQ=OFF',
     '-DRKAIQ_J2S4B_DEV=OFF', '-DRKAIQ_ENABLE_LIBDRM=OFF', '-DCMAKE_SKIP_RPATH=ON'])
run(['cmake', '--build', work / 'build', '--target', 'rkaiq', '-j', str(a.jobs)])
artifacts = work / 'artifacts'
artifacts.mkdir(exist_ok=True)
run([clang / 'bin/llvm-strip', '--strip-unneeded', work / 'build/all_lib/Release/librkaiq.so',
     '-o', artifacts / 'librkaiq-buildroot-mesh.so'])
run([sys.executable, here / 'build-hal.py', '--sdk', sdk, '--work', work, '--jobs', str(a.jobs)])
run([clang / 'bin/llvm-strip', '--strip-unneeded', work / 'hal-objects/LINKED/librkisp.so',
     '-o', artifacts / 'librkisp-buildroot.so'])

destination = sdk / 'device/rockchip/rk3576/rk3576_cm5/isp/lib64'
destination.mkdir(parents=True, exist_ok=True)
result = {'source_revision': manifest['rkaiq_revision'],
          'patch_sha256': hashlib.sha256((here / 'buildroot-android.patch').read_bytes()).hexdigest(),
          'inputs_sha256': hashlib.sha256((here / 'input-manifest.json').read_bytes()).hexdigest(),
          'target': 'aarch64-linux-android34', 'libraries': {}}
for origin, name in [('librkaiq-buildroot-mesh.so', 'librkaiq.so'), ('librkisp-buildroot.so', 'librkisp.so')]:
    path = artifacts / origin
    dynamic = subprocess.check_output([str(clang / 'bin/llvm-readelf'), '-d', str(path)], text=True)
    assert 'RPATH' not in dynamic and 'RUNPATH' not in dynamic, dynamic
    assert f'[{name}]' in dynamic, dynamic
    assert 'libc.so.6' not in dynamic and 'libstdc++' not in dynamic, dynamic
    shutil.copy2(path, destination / name)
    result['libraries'][name] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'size': path.stat().st_size}
(destination.parent / 'build-manifest.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2), flush=True)
