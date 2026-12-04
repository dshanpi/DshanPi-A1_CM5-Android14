#!/usr/bin/env python3
"""Compare AArch64 ISP39 header layouts without running target code."""
import argparse
from pathlib import Path
import json
import struct
import subprocess
import shutil
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--android-sdk', type=Path, required=True)
p.add_argument('--buildroot-kernel-headers', type=Path,
               help='Buildroot kernel include/uapi directory, including rk-video-format.h')
p.add_argument('--buildroot-rkaiq', type=Path,
               help='Buildroot RKAIQ root, containing include/common')
p.add_argument('--output', type=Path, required=True)
p.add_argument('--ported-rkaiq', type=Path, help='Patched Bionic RKAIQ source root')
p.add_argument('--require-port-match', action='store_true')
a = p.parse_args()
sdk = a.android_sdk.resolve()
work = a.output.resolve().parent
work.mkdir(parents=True, exist_ok=True)
tool = sdk / 'prebuilts/gcc/linux-x86/aarch64/gcc-arm-10.2-2020.11-x86_64-aarch64-none-linux-gnu/bin'
fields = [
    ('params_size', 'sizeof(struct isp39_isp_params_cfg)'),
    ('params_meas_offset', 'offsetof(struct isp39_isp_params_cfg, meas)'),
    ('params_others_offset', 'offsetof(struct isp39_isp_params_cfg, others)'),
    ('stat_size', 'sizeof(struct isp39_stat)'),
    ('stat_buffer_size', 'sizeof(struct rkisp39_stat_buffer)'),
    ('stat_meas_type_offset', 'offsetof(struct rkisp39_stat_buffer, meas_type)'),
    ('stat_frame_id_offset', 'offsetof(struct rkisp39_stat_buffer, frame_id)'),
    ('stat_params_id_offset', 'offsetof(struct rkisp39_stat_buffer, params_id)'),
    ('mesh_buffer_count', 'ISP2X_MESH_BUF_NUM'),
    ('mesh_info_size', 'sizeof(struct rkisp_meshbuf_info)'),
    ('mesh_head_size', 'sizeof(struct isp2x_mesh_head)'),
    ('get_mesh_info_ioctl', 'RKISP_CMD_GET_MESHBUF_INFO'),
    ('set_mesh_size_ioctl', 'RKISP_CMD_SET_MESHBUF_SIZE'),
    ('sensor_hdr_size', 'sizeof(struct rkmodule_hdr_cfg)'),
    ('get_sensor_hdr_ioctl', 'RKMODULE_GET_HDR_CFG'),
    ('set_sensor_hdr_ioctl', 'RKMODULE_SET_HDR_CFG'),
]
sources = {
    'android_kernel': (sdk / 'kernel-6.1/include/uapi', 'linux/rk-isp39-config.h'),
    'android_rkaiq': (sdk / 'external/camera_engine_rkaiq/include/common', 'rk-isp39-config.h'),
}
if a.buildroot_kernel_headers:
    sources['buildroot_kernel'] = (a.buildroot_kernel_headers.resolve(), 'linux/rk-isp39-config.h')
if a.buildroot_rkaiq:
    sources['buildroot_rkaiq'] = (a.buildroot_rkaiq.resolve() / 'include/common', 'rk-isp39-config.h')
if a.ported_rkaiq:
    sources['ported_rkaiq'] = (a.ported_rkaiq.resolve() / 'include/common', 'rk-isp39-config.h')
if a.require_port_match and not a.ported_rkaiq:
    p.error('--require-port-match requires --ported-rkaiq')
report = {'scope': 'AArch64 packed UAPI layout only; not camera functionality or full ABI compatibility', 'layouts': {}}
for name, (include, header) in sources.items():
    source = work / f'{name}.c'
    obj = work / f'{name}.o'
    raw = work / f'{name}.bin'
    source.write_text('#include <stddef.h>\n#include <sys/ioctl.h>\n#include <linux/videodev2.h>\n#include <' + header + '>\n'
                      'const unsigned long long layout_values[] = {\n' +
                      ',\n'.join(value for _, value in fields) + '\n};\n')
    # Isolate Rockchip UAPI: raw kernel include/uapi also contains videodev2.h
    # that pulls kernel-only linux/compiler.h. Use compiler-exported standard
    # userspace headers and copy only the Rockchip headers under inspection.
    with tempfile.TemporaryDirectory(prefix=name + '-', dir=work) as isolated:
        isolated = Path(isolated)
        if name.endswith('_kernel'):
            vendor_headers = include / 'linux'
            destination = isolated / 'linux'
        else:
            vendor_headers = include
            destination = isolated / 'common'
        destination.mkdir(parents=True, exist_ok=True)
        for vendor_header in vendor_headers.glob('rk*.h'):
            shutil.copy2(vendor_header, destination / vendor_header.name)
        subprocess.run([str(tool / 'aarch64-none-linux-gnu-gcc'), '-I', str(isolated), '-I', str(destination),
                        '-c', str(source), '-o', str(obj)], check=True)
    subprocess.run([str(tool / 'aarch64-none-linux-gnu-objcopy'), '-O', 'binary',
                    '-j', '.rodata', str(obj), str(raw)], check=True)
    values = struct.unpack('<' + 'Q' * len(fields), raw.read_bytes())
    report['layouts'][name] = dict(zip((key for key, _ in fields), values))
for family in ('buildroot', 'android'):
    if family + '_kernel' in sources and family + '_rkaiq' in sources:
        report[family + '_local_layout_match'] = report['layouts'][family + '_kernel'] == report['layouts'][family + '_rkaiq']
for name in ('buildroot_rkaiq', 'ported_rkaiq'):
    if name in sources:
        report[name + '_matches_android_kernel'] = report['layouts'][name] == report['layouts']['android_kernel']
a.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
if a.require_port_match and not report['ported_rkaiq_matches_android_kernel']:
    raise SystemExit('Ported RKAIQ UAPI differs from Android kernel')
