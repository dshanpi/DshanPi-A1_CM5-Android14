#!/system/bin/sh
# Temporary recovery of the CM5 AIC combo after the observed deep-sleep failure.
# Run explicitly as root. This is not a suspend/resume driver fix.
set -eu
export PATH=/system/bin:/vendor/bin
[ "$(id -u)" = 0 ] || { echo 'Run with adb shell su 0 sh ...' >&2; exit 1; }
[ "$(getprop ro.product.device)" = rk3576_cm5 ] || exit 1
CONTROLLER=2a320000.mmc
BASE=/sys/bus/platform/drivers/dwmmc_rockchip
[ -L "$BASE/$CONTROLLER" ] || exit 1

# Verify the hardcoded host contains the actual AIC SDIO device before unbinding.
FOUND=0
for node in /sys/bus/sdio/devices/*; do
    case "$(readlink -f "$node")" in
        /sys/devices/platform/$CONTROLLER/*)
            [ "$(cat "$node/vendor")" = 0xc8a1 ] && FOUND=1
            ;;
    esac
done
[ "$FOUND" = 1 ] || { echo 'Expected AIC SDIO device not found.' >&2; exit 1; }
WIFI=$(settings get global wifi_on)
BT=$(settings get global bluetooth_on)
restore() {
    set +e
    [ -L "$BASE/$CONTROLLER" ] || echo "$CONTROLLER" > "$BASE/bind"
    for module in aic8800_bsp aic8800_btlpm aic8800_fdrv; do
        grep -q "^$module " /proc/modules || insmod "/vendor_dlkm/lib/modules/$module.ko"
    done
    case "$WIFI" in 1|2) cmd wifi set-wifi-enabled enabled ;; esac
    [ "$BT" = 1 ] && cmd bluetooth_manager enable
    echo cm5-radio-recovery > /sys/power/wake_unlock
}
trap restore EXIT
echo 'cm5-radio-recovery 60000000000' > /sys/power/wake_lock
cmd bluetooth_manager disable
cmd wifi set-wifi-enabled disabled
sleep 3
for module in aic8800_fdrv aic8800_btlpm aic8800_bsp; do
    if grep -q "^$module " /proc/modules; then rmmod "$module"; fi
done
echo "$CONTROLLER" > "$BASE/unbind"
sleep 1
echo "$CONTROLLER" > "$BASE/bind"
sleep 1
echo 'SDIO controller reset; restoring modules and the previous radio switch states.'
