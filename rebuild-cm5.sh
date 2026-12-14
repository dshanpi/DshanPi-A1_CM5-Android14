#!/bin/bash
# Run from an Android 14 SDK after applying cm5-android14-overlay.tar.gz.
set -eo pipefail
SDK="$(pwd -P)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
test -f "$SDK/build/envsetup.sh" || { echo 'Run from the Android SDK root.' >&2; exit 1; }
JOBS="${JOBS:-8}"
BOARD_MODE="${BOARD_MODE:-usb}"
case "$BOARD_MODE" in
    usb) DTS=rk3576-dshanpi-cm5-android ;;
    pcie1) DTS=rk3576-dshanpi-cm5-pcie1-android ;;
    *) echo 'BOARD_MODE must be usb or pcie1.' >&2; exit 1 ;;
esac
export CM5_BOARD_MODE="$BOARD_MODE"
HOST_BIN="$SDK/out/cm5-host-bin"
mkdir -p "$HOST_BIN"
ln -sfn "$SDK/prebuilts/build-tools/linux-x86/bin/py3-cmd" "$HOST_BIN/python"
ln -sfn "$SDK/prebuilts/build-tools/linux-x86/bin/py2-cmd" "$HOST_BIN/python2"
export PATH="$HOST_BIN:$SDK/prebuilts/clang/host/linux-x86/clang-r487747c/bin:$PATH"
export LC_ALL=C.UTF-8
export BUILD_NUMBER="${BUILD_NUMBER:-cm5_20261214_r5}"
source build/envsetup.sh >/dev/null
lunch rk3576_cm5-userdebug

# Kati treats build_number.txt as order-only. Invalidate just the generated
# properties if a previous incremental build used a different build number.
python3 - "$OUT" "$BUILD_NUMBER" <<'PY'
from pathlib import Path
import re, sys
out = Path(sys.argv[1]).resolve()
if out.name != 'rk3576_cm5':
    raise SystemExit('Unexpected CM5 output directory: ' + str(out))
props = [out / 'system/build.prop', out / 'vendor/build.prop',
         out / 'ramdisk/system/etc/ramdisk/build.prop',
         out / 'obj/PACKAGING/system_build_prop_intermediates/buildinfo.prop']
props += [out / name / 'etc/build.prop' for name in
          ('product', 'system_ext', 'odm', 'vendor_dlkm', 'system_dlkm', 'odm_dlkm')]
for p in props:
    if not p.is_file():
        continue
    if p.is_symlink() or not p.resolve().is_relative_to(out):
        raise SystemExit('Unexpected generated property path: ' + str(p))
    versions = re.findall(r'^ro\.(?:\w+\.)?build\.version\.incremental=(.+)$', p.read_text(), re.M)
    if versions and any(v != sys.argv[2] for v in versions):
        print('Regenerating', p.relative_to(out))
        p.unlink()
PY

(
    cd u-boot
    ./make.sh rk3576
)
make -C kernel-6.1 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LLVM=1 LLVM_IAS=1 \
    rockchip_defconfig android-14.config rk3576.config cm5_android.config
make -C kernel-6.1 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LLVM=1 LLVM_IAS=1 \
    "$DTS.img" -j"$JOBS"
mkdir -p kernel-6.1/cm5-dtb
cp "kernel-6.1/arch/arm64/boot/dts/rockchip/$DTS.dtb" kernel-6.1/cm5-dtb/rk-kernel.dtb
test "$(find kernel-6.1/cm5-dtb -maxdepth 1 -name '*.dtb' | wc -l)" -eq 1 || {
    echo 'Unexpected extra DTBs in kernel-6.1/cm5-dtb; inspect before building.' >&2
    exit 1
}
export CONFIG_AIC_FW_PATH='"/vendor/etc/firmware"'
make -C kernel-6.1 ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- LLVM=1 LLVM_IAS=1 \
    M="$SDK/external/wifi_driver/aic8800" -j"$JOBS"
find external/wifi_driver kernel-6.1/drivers/net/wireless/rockchip_wlan \
    -name '*.ko' -print | sort > external/wifi_driver/wifi.load
while IFS= read -r module; do llvm-strip --strip-debug "$module"; done < external/wifi_driver/wifi.load
mkdir -p "$OUT"
cp kernel-6.1/arch/arm64/boot/Image "$OUT/kernel"
(
    cd u-boot
    ./scripts/pack_resource.sh ../kernel-6.1/resource.img
    cp resource.img ../kernel-6.1/resource.img
)
bash "$SCRIPT_DIR/tools/isp/build-isp.sh"
make -j"$JOBS"
make -j"$JOBS" lpunpack
./mkimage.sh
IMAGE="$SDK/rockdev/Image-rk3576_cm5"
bash "$SCRIPT_DIR/package-cm5.sh" "$SDK"
printf 'Image: %s\n' "$IMAGE/update.img"
