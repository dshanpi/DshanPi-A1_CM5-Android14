#!/usr/bin/env python3
"""Compare AArch64 ISP39 header layouts without running target code."""
import argparse
from pathlib import Path
import json
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--android-sdk', type=Path, required=True)
p.add_argument('--buildroot-kernel-headers', type=Path, required=True,
               help='Buildroot kernel include/uapi directory, including rk-video-format.h')
p.add_argument('--buildroot-rkaiq', type=Path, required=True,
               help='Buildroot RKAIQ root, containing include/common')
p.add_argument('--output', type=Path, required=True)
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
]
sources = {
    'buildroot_kernel': (a.buildroot_kernel_headers.resolve(), 'linux/rk-isp39-config.h'),
    'buildroot_rkaiq': (a.buildroot_rkaiq.resolve() / 'include/common', 'rk-isp39-config.h'),
    'android_kernel': (sdk / 'kernel-6.1/include/uapi', 'linux/rk-isp39-config.h'),
    'android_rkaiq': (sdk / 'external/camera_engine_rkaiq/include/common', 'rk-isp39-config.h'),
}
report = {'scope': 'AArch64 packed UAPI layout only; not camera functionality or full ABI compatibility', 'layouts': {}}
for name, (include, header) in sources.items():
    source = work / f'{name}.c'
    obj = work / f'{name}.o'
    raw = work / f'{name}.bin'
    source.write_text('#include <stddef.h>\n#include <' + header + '>\n'
                      'const unsigned long long layout_values[] = {\n' +
                      ',\n'.join(value for _, value in fields) + '\n};\n')
    subprocess.run([str(tool / 'aarch64-none-linux-gnu-gcc'), '-I', str(include), '-I', str(include.parent),
                    '-c', str(source), '-o', str(obj)], check=True)
    subprocess.run([str(tool / 'aarch64-none-linux-gnu-objcopy'), '-O', 'binary',
                    '-j', '.rodata', str(obj), str(raw)], check=True)
    values = struct.unpack('<' + 'Q' * len(fields), raw.read_bytes())
    report['layouts'][name] = dict(zip((key for key, _ in fields), values))
for family in ('buildroot', 'android'):
    report[family + '_local_layout_match'] = report['layouts'][family + '_kernel'] == report['layouts'][family + '_rkaiq']
report['buildroot_rkaiq_matches_android_kernel'] = report['layouts']['buildroot_rkaiq'] == report['layouts']['android_kernel']
a.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
