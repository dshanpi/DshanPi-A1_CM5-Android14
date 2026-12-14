#!/usr/bin/env python3
"""Unpack the shipped RKFW/RKAF and check its actual boot and filesystem payloads."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdk', type=Path, required=True)
p.add_argument('--image', type=Path, required=True)
p.add_argument('--work', type=Path, required=True)
a = p.parse_args()
sdk = a.sdk.resolve()
image = a.image.resolve()
work = a.work.resolve()
work.mkdir(parents=True, exist_ok=False)
pack = sdk / 'RKTools/linux/Linux_Pack_Firmware/rockdev'
out = sdk / 'out/target/product/rk3576_cm5'
stage = image.parent
records = []

def run(cmd, cwd=None):
    print('+', ' '.join(str(x) for x in cmd), flush=True)
    try:
        return subprocess.check_output([str(x) for x in cmd], cwd=cwd, stderr=subprocess.STDOUT, text=True)
    except subprocess.CalledProcessError as error:
        print(error.output, flush=True)
        raise

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

def same(label, actual, expected):
    actual_sha, expected_sha = sha(actual), sha(expected)
    assert actual_sha == expected_sha, f'{label}: {actual} differs from {expected}'
    records.append({'check': label, 'result': 'pass', 'sha256': actual_sha, 'bytes': actual.stat().st_size})

def one(root, name):
    paths = list(root.rglob(name))
    assert len(paths) == 1, f'{name}: expected one file, found {paths}'
    return paths[0]

fw = work / 'rkfw'
fw.mkdir()
(work / 'rkfw-unpack.txt').write_text(run([pack / 'rkImageMaker', '-unpack', image, fw]))
same('RKFW loader', fw / 'boot.bin', stage / 'MiniLoaderAll.bin')
parts = work / 'rkaf'
parts.mkdir()
unpack_log = run([pack / 'afptool', '-unpack', fw / 'firmware.img', parts])
(work / 'rkaf-unpack.txt').write_text(unpack_log)
manifest = one(parts, 'package-file')
# afptool 2.29 overwrites the extracted package-file with a flattened CRLF list.
# Verify the original payload directly using the offset/size from its unpack log,
# then also compare the generated list semantically to catch missing entries.
locations = re.findall(r'/package-file\s+offset=(0x[0-9A-Fa-f]+)\s+size=(0x[0-9A-Fa-f]+)', unpack_log)
assert len(locations) == 1, f'Cannot locate original package-file: {locations}'
offset, size = (int(x, 16) for x in locations[0])
assert 0 < size <= 1024 * 1024 and offset + size <= (fw / 'firmware.img').stat().st_size
with (fw / 'firmware.img').open('rb') as f:
    f.seek(offset)
    original_manifest = work / 'embedded-package-file.txt'
    original_manifest.write_bytes(f.read(size))
same('embedded partition manifest', original_manifest, stage / 'package-file')

def entries(path):
    return [tuple(line.split()[:2]) for line in path.read_text().splitlines()
            if line.strip() and not line.lstrip().startswith('#')]

expected_entries = [(name, Path(source).name) for name, source in entries(original_manifest)
                    if source != 'RESERVED']
actual_entries = entries(manifest)
assert actual_entries == expected_entries, 'Unpacked partition list differs from embedded original'
records.append({'check': 'unpacked partition manifest entries', 'result': 'pass', 'entries': actual_entries})
partitions = {}
for line in manifest.read_text(errors='replace').splitlines():
    line = line.strip()
    if not line or line.startswith('#'):
        continue
    name, source = line.split()[:2]
    if source == 'RESERVED' or name == 'package-file':
        continue
    filename = Path(source).name
    extracted = one(parts, filename)
    same(f'RKAF {name}', extracted, stage / filename)
    partitions[name] = extracted
for name in ('uboot', 'boot', 'recovery', 'dtbo', 'vbmeta', 'super'):
    assert name in partitions, f'Missing partition: {name}'

# Validate flash destinations as well as file content. A correct payload at an
# incorrect LBA would pass content-only extraction checks but fail on hardware.
parameter = partitions['parameter'].read_text()
layout = {name: (int(size, 16) * 512, int(start, 16))
          for size, start, name in re.findall(r'(0x[0-9a-fA-F]+)@(0x[0-9a-fA-F]+)\(([^)]+)\)', parameter)}
with (fw / 'firmware.img').open('rb') as f:
    rkaf_header = f.read(2048)
assert rkaf_header[:4] == b'RKAF'
entry_count = struct.unpack_from('<I', rkaf_header, 136)[0]
assert 1 <= entry_count <= 16
for i in range(entry_count):
    name, filename, data_offset, flash_lba, used, data_size = struct.unpack_from('<32s64sIIII', rkaf_header, 140 + 112 * i)
    name = name.split(b'\0', 1)[0].decode()
    if name not in layout:
        continue
    capacity, expected_lba = layout[name]
    assert flash_lba == expected_lba, f'{name}: RKAF flash address differs from GPT parameter'
    records.append({'check': f'RKAF flash address {name}', 'result': 'pass', 'lba': flash_lba})
    payload = partitions[name]
    with payload.open('rb') as f:
        prefix = f.read(28)
    is_sparse = struct.unpack_from('<I', prefix)[0] == 0xED26FF3A
    expanded_size = struct.unpack_from('<I', prefix, 12)[0] * struct.unpack_from('<I', prefix, 16)[0] if is_sparse else payload.stat().st_size
    assert expanded_size <= capacity, f'{name}: expanded image exceeds partition capacity'
    records.append({'check': f'partition capacity {name}', 'result': 'pass', 'image_bytes': expanded_size,
                    'capacity_bytes': capacity, 'payload_format': 'android-sparse' if is_sparse else 'raw'})

dtb = sdk / 'kernel-6.1/cm5-dtb/rk-kernel.dtb'
for name in ('boot', 'recovery'):
    boot_out = work / f'{name}-unpacked'
    info = run(['python3', sdk / 'system/tools/mkbootimg/unpack_bootimg.py',
                '--boot_img', partitions[name], '--out', boot_out])
    (work / f'{name}-header.txt').write_text(info)
    assert 'androidboot.selinux=permissive' not in info, f'{name}: permissive boot flag'
    assert 'selinux=0' not in info and 'root=PARTUUID' not in info, f'{name}: invalid boot flags'
    same(f'{name} kernel', boot_out / 'kernel', out / 'kernel')
    same(f'{name} single DTB', boot_out / 'dtb', dtb)
    same(f'{name} resource', boot_out / 'second', sdk / 'kernel-6.1/resource.img')
    resource_out = work / f'{name}-resource'
    resource_out.mkdir()
    (work / f'{name}-resource.txt').write_text(run([
        sdk / 'kernel-6.1/scripts/resource_tool', '--unpack', f'--image={boot_out / "second"}'], cwd=resource_out))
    same(f'{name} resource DTB', one(resource_out, 'rk-kernel.dtb'), dtb)

host = sdk / 'out/host/linux-x86/bin'
def raw(source, dest):
    with source.open('rb') as f:
        sparse = struct.unpack('<I', f.read(4))[0] == 0xED26FF3A
    if not sparse:
        return source
    print(run([host / 'simg2img', source, dest]), end='')
    return dest

super_raw = raw(partitions['super'], work / 'super.raw.img')
assert super_raw.stat().st_size == layout['super'][0], 'Super image size differs from GPT partition size'
with super_raw.open('rb') as f:
    for offset in (4096, 8192):
        f.seek(offset)
        geometry = f.read(52)
        magic, struct_size = struct.unpack_from('<II', geometry)
        assert magic == 0x616c4467 and struct_size == 52, f'Invalid super geometry at {offset}'
        assert hashlib.sha256(geometry[:8] + bytes(32) + geometry[40:]).digest() == geometry[8:40], 'Super geometry checksum mismatch'
        records.append({'check': f'super geometry at byte {offset}', 'result': 'pass', 'magic': hex(magic)})
logical = work / 'logical'
logical.mkdir()
(work / 'super-layout.txt').write_text(run([host / 'lpdump', super_raw]))
(work / 'super-unpack.txt').write_text(run([host / 'lpunpack', super_raw, logical]))
for partition in sorted(logical.glob('*.img')):
    if not partition.stat().st_size:
        continue
    expected = out / partition.name
    assert expected.is_file(), f'Unexpected logical partition {partition.name}'
    expected_raw = raw(expected, work / f'expected-{partition.name}')
    same(f'super logical partition {partition.stem}', partition, expected_raw)
for name in ('system', 'vendor', 'vendor_dlkm', 'product'):
    assert (logical / f'{name}.img').is_file(), f'Missing logical partition {name}'

dump_dir = work / 'payload-files'
dump_dir.mkdir()
vendor_paths = [
    'etc/bluetooth/bt_vendor.conf', 'etc/camera/camera3_profiles.xml', 'etc/media_profiles_V1_0.xml',
    'etc/init.insmod.cfg', 'etc/wifi/wifi.load', 'etc/init/init.cm5.rc', 'etc/fstab.rk30board',
    'lib64/libbt-vendor-aic.so', 'lib64/libwifi-hal-aic.so',
]
iq = one(out / 'vendor', 'ov13850_ZC-OV13850R2A-V1_Largan-50064B31.json')
vendor_paths.append(str(iq.relative_to(out / 'vendor')))
if (sdk / 'device/rockchip/rk3576/rk3576_cm5/isp/Android.bp').is_file():
    vendor_paths += ['lib64/librkaiq.so', 'lib64/librkisp.so']
vendor_paths += [str(f.relative_to(out / 'vendor')) for f in (out / 'vendor/etc/firmware').glob('*8800d80*') if f.is_file()]
checks = [('vendor', path) for path in vendor_paths]
checks += [('system', 'build.prop'), ('vendor', 'build.prop')]
checks += [(part, 'etc/build.prop') for part in
           ('product', 'system_ext', 'odm', 'vendor_dlkm', 'system_dlkm', 'odm_dlkm')]
checks += [('vendor_dlkm', f'lib/modules/{name}.ko') for name in ('aic8800_bsp', 'aic8800_btlpm', 'aic8800_fdrv')]
if (sdk / 'device/rockchip/rk3576/rk3576_cm5/desktop/Android.mk').is_file():
    checks += [
        ('product', 'app/CM5SmartDock/CM5SmartDock.apk'),
        ('system_ext', 'etc/init/init.cm5-desktop.rc'),
        ('system_ext', 'bin/cm5-desktop-init.sh'),
        ('system_ext', 'etc/cm5-desktop/preferences.xml'),
        ('system', 'etc/permissions/android.software.freeform_window_management.xml'),
    ]
if (sdk / 'device/rockchip/rk3576/rk3576_cm5/display/Android.bp').is_file():
    checks += [('system_ext', 'app/CM5Display/CM5Display.apk'),
               ('vendor', 'overlay/framework-res__auto_generated_rro_vendor.apk')]
for i, (partition, path) in enumerate(checks):
    dest = dump_dir / str(i)
    # The SDK's system.img contains the root filesystem and a /system directory.
    # debugfs does not resolve the absolute /etc -> /system/etc symlink for us.
    filesystem_path = f'system/{path}' if partition == 'system' else path
    run(['debugfs', '-R', f'dump /{filesystem_path} {dest}', logical / f'{partition}.img'])
    same(f'filesystem {partition}/{path}', dest, out / partition / path)

report = {'scope': 'static image validation; no board was flashed or functionally tested',
          'image': str(image), 'sha256': sha(image), 'bytes': image.stat().st_size, 'checks': records}
(work / 'package-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(f'{len(records)} package checks passed. SHA256: {report["sha256"]}', flush=True)
