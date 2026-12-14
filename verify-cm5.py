#!/usr/bin/env python3
"""Static build validation. Does not test a physical board."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--sdk', type=Path, required=True)
p.add_argument('--dtb', type=Path, required=True)
p.add_argument('--mode', choices=('usb', 'pcie1'), default='usb')
p.add_argument('--installed-root', type=Path)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
records = []

def record(name, actual, expected):
    assert actual == expected, f'{name}: {actual!r} != {expected!r}'
    records.append({'check': name, 'result': 'pass', 'value': actual})

def get(node, prop, kind='s', default=None):
    result = subprocess.run(['fdtget', '-t', kind, str(a.dtb), node, prop], capture_output=True, text=True)
    if result.returncode:
        if default is not None:
            return default
        raise RuntimeError(result.stderr)
    return result.stdout.strip() if kind == 's' else [int(x) for x in result.stdout.split()]

def node(label):
    return get('/__symbols__', label)

def phandle(label):
    return get(node(label), 'phandle', 'u')[0]

def status(label):
    path = node(label)
    while path:
        if get(path, 'status', default='okay') not in ('okay', 'ok'):
            return 'disabled'
        path = path.rsplit('/', 1)[0]
    return 'okay'

record('DT model', get('/', 'model'), 'DshanPi A1 CM5 Android 14')
record('Android DT has no Linux root=PARTUUID', 'root=PARTUUID' in get('/chosen', 'bootargs'), False)
for label in ('gmac0', 'gmac1', 'sdio', 'uart7', 'es8388', 'es8388_sound', 'gt911_cm5',
              'cm5_rtc', 'fan', 'pcie0', 'usb_drd0_dwc3', 'usbc0', 'ov13850_0', 'ov13850_1', 'ov13850_2'):
    record(f'{label} enabled', status(label), 'okay')
for label in ('hym8563', 'icm42607_acc', 'icm42607_gyro', 'ws2812', 'ufs', 'vcc_pcie_pwr'):
    record(f'{label} disabled', status(label), 'disabled')
record('RTC binding', get(node('cm5_rtc'), 'compatible'), 'nxp,pcf8563')
record('RTC bus/address', node('cm5_rtc'), '/i2c@2ac70000/rtc@51')
record('RTC alias', get('/aliases', 'rtc0'), node('cm5_rtc'))
record('fan PWM', get(node('fan'), 'pwms', 'u'), [phandle('pwm2_8ch_5'), 0, 50000, 0])
record('touch reset GPIO (goodix physical low/high sequence)', get(node('gt911_cm5'), 'reset-gpios', 'u'), [phandle('gpio0'), 17, 0])
record('touch IRQ GPIO', get(node('gt911_cm5'), 'irq-gpios', 'u'), [phandle('gpio3'), 24, 0])
record('HDMI does not drive SDIO D2', get(node('hdmi'), 'enable-gpios', default='absent'), 'absent')
record('SD power rail', get(node('sdmmc'), 'vmmc-supply', 'u'), [phandle('vcc_sdcard_pwr')])
record('SDIO stale clock removed', get(node('sdio_pwrseq'), 'clocks', default='absent'), 'absent')
record('Rockchip suspend enabled', status('rockchip_suspend'), 'okay')
record('CM5 VCCIO2/3/4 suspend retention', get(node('rockchip_suspend'), 'rockchip,sleep-io-ret-config', 'u'), [0x1c])
record('SDIO keep power', get(node('sdio'), 'keep-power-in-suspend', 'u'), [])
record('SDIO power sequence', get(node('sdio'), 'mmc-pwrseq', 'u'), [phandle('sdio_pwrseq')])
record('SDIO M1 bus', get(node('sdio'), 'pinctrl-0', 'u'),
       [phandle(label) for label in ('sdmmc1m1_bus4', 'sdmmc1m1_clk', 'sdmmc1m1_cmd')])
record('WLAN enable', get(node('wireless_wlan'), 'WIFI,poweren_gpio', 'u'), [phandle('gpio4'), 8, 0])
record('WLAN reset', get(node('sdio_pwrseq'), 'reset-gpios', 'u'), [phandle('gpio4'), 8, 1])
record('Bluetooth enable', get(node('wireless_bluetooth'), 'BT,reset_gpio', 'u'), [phandle('gpio4'), 10, 0])
record('SDIO supply retained', get(node('vcc_3v3_s3') + '/regulator-state-mem', 'regulator-on-in-suspend', 'u'), [])
for label in ('rgmii_phy0', 'rgmii_phy1'):
    record(f'{label} delay', get(node(label), 'rx-internal-delay-ps', 'u'), [1900])
record('PCIe1 mode', status('pcie1'), 'okay' if a.mode == 'pcie1' else 'disabled')
record('USB1 mode', status('usb_drd1_dwc3'), 'disabled' if a.mode == 'pcie1' else 'okay')
record('user LED mode', status('cm5_leds'), 'disabled' if a.mode == 'pcie1' else 'okay')
if a.mode == 'pcie1':
    record('PCIe1 reworked PERST', get(node('pcie1'), 'reset-gpios', 'u'), [phandle('gpio4'), 23, 0])
else:
    record('user LED GPIO', get(node('cm5_user_led'), 'gpios', 'u'), [phandle('gpio4'), 23, 0])

cfg = (a.sdk / 'kernel-6.1/.config').read_text()
for symbol in ('ROCKCHIP_SUSPEND_MODE', 'CM5_YT8521_PHY', 'TOUCHSCREEN_GOODIX', 'SENSORS_PWM_FAN', 'VIDEO_OV13850',
               'SND_SOC_ES8323', 'RTC_DRV_PCF8563', 'LEDS_GPIO', 'BLK_DEV_NVME',
               'GPIO_SYSFS', 'I2C_CHARDEV', 'SPI_SPIDEV', 'SECURITY_SELINUX'):
    record(f'CONFIG_{symbol}', f'CONFIG_{symbol}=y\n' in cfg, True)
for symbol in ('TOUCHSCREEN_GT1X', 'TOUCHSCREEN_GT9XX'):
    record(f'CONFIG_{symbol} disabled', f'# CONFIG_{symbol} is not set\n' in cfg, True)

product = a.sdk / 'device/rockchip/rk3576/rk3576_cm5'
camera = ET.parse(product / 'camera3_profiles_cm5.xml').getroot().findall('Profiles')
record('camera module IDs', [x.attrib['moduleId'] for x in camera], ['m00', 'm01', 'm02'])
record('camera names', [x.attrib['name'] for x in camera], ['ov13850'] * 3)
recording = ET.parse(product / 'media_profiles_default.xml').getroot().findall('CamcorderProfiles')
record('recording camera IDs', [x.attrib['cameraId'] for x in recording], ['0', '1', '2'])
for camera_profile in recording:
    hd = camera_profile.find("EncoderProfile[@quality='1080p']/Video")
    record(f'camera {camera_profile.attrib["cameraId"]} recording profile',
           [hd.attrib[k] for k in ('width', 'height', 'frameRate')], ['1920', '1080', '30'])
iq = a.sdk / 'external/camera_engine_rkaiq/iqfiles/isp39/ov13850_ZC-OV13850R2A-V1_Largan-50064B31.json'
record('IQ automatic exposure', 'RK_AIQ_OP_MODE_AUTO' in iq.read_text(), True)
json.loads(iq.read_text())
record('Bluetooth UART', 'UartPort = /dev/ttyS7' in (product / 'bt_vendor.conf').read_text(), True)
record('No absent amplifier controls', 'aw87xxx' in (a.sdk / 'hardware/rockchip/audio/tinyalsa_hal/codec_config/cm5_es8388_config.h').read_text(), False)

modules = list((a.sdk / 'external/wifi_driver/aic8800').glob('*/*.ko'))
record('AIC module count', len(modules), 3)
for module in sorted(modules):
    vermagic = subprocess.check_output(['modinfo', '-F', 'vermagic', str(module)], text=True).strip()
    record(f'{module.name} vermagic', vermagic, '6.1.141 SMP preempt mod_unload modversions aarch64')
    if module.name == 'aic8800_bsp.ko':
        record('AIC Android firmware directory', b'/vendor/etc/firmware' in module.read_bytes(), True)

if a.installed_root:
    root = a.installed_root
    def identical(name, source, installed):
        record(name, hashlib.sha256(installed.read_bytes()).hexdigest(), hashlib.sha256(source.read_bytes()).hexdigest())
    identical('installed kernel', a.sdk / 'kernel-6.1/arch/arm64/boot/Image', root / 'kernel')
    identical('installed single DTB', a.dtb, root / 'dtb.img')
    identical('installed camera profiles', product / 'camera3_profiles_cm5.xml', root / 'vendor/etc/camera/camera3_profiles.xml')
    identical('installed recording profiles', product / 'media_profiles_default.xml', root / 'vendor/etc/media_profiles_V1_0.xml')
    identical('installed Bluetooth config', product / 'bt_vendor.conf', root / 'vendor/etc/bluetooth/bt_vendor.conf')
    identical('installed module loader config', product / 'init.insmod.cfg', root / 'vendor/etc/init.insmod.cfg')
    identical('installed Wi-Fi module list', a.sdk / 'external/wifi_driver/wifi.load', root / 'vendor/etc/wifi/wifi.load')
    fstab = (root / 'vendor/etc/fstab.rk30board').read_text()
    for entry in ('voldmanaged=usb:auto', 'voldmanaged=pcie:auto', 'voldmanaged=sdcard1:auto',
                  'vendor_dlkm /vendor_dlkm'):
        record(f'Android storage mapping {entry}', entry in fstab, True)
    candidates = list((root / 'vendor').rglob(iq.name))
    record('installed IQ count', len(candidates), 1)
    identical('installed camera IQ', iq, candidates[0])
    record('vendor module symlink', os.readlink(root / 'vendor/lib/modules'), '/vendor_dlkm/lib/modules')
    for module in modules:
        identical(f'installed {module.name}', module, root / 'vendor_dlkm/lib/modules' / module.name)
    for library in ('libbt-vendor-aic.so', 'libwifi-hal-aic.so'):
        record(f'installed {library}', (root / 'vendor/lib64' / library).is_file(), True)
    if (product / 'isp/Android.bp').is_file():
        isp_manifest = json.loads((product / 'isp/build-manifest.json').read_text())
        record('ISP source revision', isp_manifest['source_revision'], '357a6f0ef66ff2ff0dbada5eca9bbf608e19e499')
        record('ISP target runtime', isp_manifest['target'], 'aarch64-linux-android34')
        for library in ('librkaiq.so', 'librkisp.so'):
            identical(f'installed Buildroot ISP {library}', product / 'isp/lib64' / library, root / 'vendor/lib64' / library)
            record(f'ISP manifest {library}', hashlib.sha256((root / 'vendor/lib64' / library).read_bytes()).hexdigest(),
                   isp_manifest['libraries'][library]['sha256'])
    firmware = sorted(x for x in (a.sdk / 'hardware/aic/firmware/aicsdio').rglob('*') if x.is_file())
    assert firmware, 'No AIC SDIO firmware sources found'
    for source in firmware:
        installed = root / 'vendor/etc/firmware' / source.name
        assert installed.read_bytes() == source.read_bytes(), f'AIC firmware mismatch: {source.name}'
    records.append({'check': 'complete AIC SDIO firmware set', 'result': 'pass', 'files': len(firmware)})
    props = '\n'.join(path.read_text() for path in root.glob('*/build.prop'))
    record('Android release', 'ro.build.version.release=14' in props, True)
    record('Android API', 'ro.build.version.sdk=34' in props, True)
    record('CM5 model property', '=DshanPi A1 CM5' in props, True)
    build = (a.sdk / 'out/soong/build_number.txt').read_text().strip()
    if os.environ.get('BUILD_NUMBER'):
        record('requested build number', build, os.environ['BUILD_NUMBER'])
    record('Android build number', f'ro.build.version.incremental={build}' in props.splitlines(), True)
    record('Android display ID', any(line.startswith('ro.build.display.id=') and build in line.split()
                                     for line in props.splitlines()), True)
    fingerprint = (root / 'build_fingerprint.txt').read_text().strip()
    record('fingerprint includes build number', f'/{build}:' in fingerprint, True)
    for part in ('system', 'vendor', 'product', 'system_ext', 'odm', 'vendor_dlkm',
                 'system_dlkm', 'odm_dlkm', 'bootimage'):
        path = root / part / ('build.prop' if part in ('system', 'vendor') else 'etc/build.prop')
        if part == 'bootimage':
            path = root / 'ramdisk/system/etc/ramdisk/build.prop'
        lines = path.read_text().splitlines()
        record(f'{part} build number', f'ro.{part}.build.version.incremental={build}' in lines, True)
        record(f'{part} fingerprint', f'ro.{part}.build.fingerprint={fingerprint}' in lines, True)
    desktop = product / 'desktop'
    if (desktop / 'Android.mk').is_file():
        for source, relative in (
            ('SmartDock-1.15.0.apk', 'product/app/CM5SmartDock/CM5SmartDock.apk'),
            ('init.cm5-desktop.rc', 'system_ext/etc/init/init.cm5-desktop.rc'),
            ('cm5-desktop-init.sh', 'system_ext/bin/cm5-desktop-init.sh'),
            ('preferences.xml', 'system_ext/etc/cm5-desktop/preferences.xml'),
        ):
            identical(f'installed desktop {source}', desktop / source, root / relative)
        for prop in ('vendor.hwc.enable_display_configs=true',
                     'persist.vendor.resolution.HDMI-A-1=Auto',
                     'persist.vendor.resolution.DP-1=Auto'):
            record(f'desktop display property {prop}', prop in props.splitlines(), True)
        identical('freeform feature installed',
                  a.sdk / 'frameworks/native/data/etc/android.software.freeform_window_management.xml',
                  root / 'system/etc/permissions/android.software.freeform_window_management.xml')
    if (product / 'display/Android.bp').is_file():
        apk = root / 'system_ext/app/CM5Display/CM5Display.apk'
        record('display controller installed', apk.is_file(), True)
        aapt = a.sdk / 'out/host/linux-x86/bin/aapt2'
        manifest_dump = subprocess.check_output([str(aapt), 'dump', 'xmltree', str(apk),
                                                '--file', 'AndroidManifest.xml'], text=True)
        for token in ('org.dshanpi.display', 'SECONDARY_HOME', 'DisplaySettingsActivity',
                      'MODIFY_USER_PREFERRED_DISPLAY_MODE', 'INTERNAL_SYSTEM_WINDOW'):
            record(f'display APK manifest {token}', token in manifest_dump, True)
        # This SDK enforces framework DEVICE_PACKAGE_OVERLAYS as a generated vendor RRO.
        resource_dump = subprocess.check_output([str(aapt), 'dump', 'resources',
                            str(root / 'vendor/overlay/framework-res__auto_generated_rro_vendor.apk')], text=True)
        record('framework secondary launcher package', '"org.dshanpi.display"' in resource_dump, True)
        section = resource_dump.split('bool/config_useSystemProvidedLauncherForSecondary\n')[1].split('resource ')[0]
        record('framework secondary launcher enabled', '() true' in section, True)

a.output.parent.mkdir(parents=True, exist_ok=True)
a.output.write_text(json.dumps({'scope': 'static only; hardware untested', 'dtb': str(a.dtb),
                              'mode': a.mode, 'checks': records}, ensure_ascii=False, indent=2) + '\n')
print(f'{len(records)} static checks passed ({a.mode}). Hardware acceptance remains pending.')
