#!/system/bin/sh
# Read-only CM5 Android diagnostics. Does not toggle radios or write storage.
section() { printf '\n===== %s =====\n' "$1"; }
section identity
getprop ro.product.model
getprop ro.build.fingerprint
getprop ro.build.version.release
getprop sys.boot_completed
getenforce
uname -a
section hardware
cat /proc/device-tree/model
cat /proc/meminfo | head -4
ls -l /dev/block/by-name
section network
ip -br link
ip -br address
for iface in eth0 eth1 wlan0; do
    printf '%s: ' "$iface"
    cat "/sys/class/net/$iface/address" 2>/dev/null
    cat "/sys/class/net/$iface/operstate" 2>/dev/null
done
section wifi
cmd wifi status
ls -l /sys/bus/sdio/devices
lsmod | grep aic
section bluetooth
dumpsys bluetooth_manager | head -70
ls -l /dev/ttyS7
for radio in /sys/class/rfkill/rfkill*; do
    printf '%s ' "$radio"
    cat "$radio/name" "$radio/type" "$radio/state" 2>/dev/null
done
section display
for connector in /sys/class/drm/card*-*; do
    printf '%s ' "$connector"
    cat "$connector/status" "$connector/modes" 2>/dev/null
done
dumpsys SurfaceFlinger --display-id
section touch
cat /proc/bus/input/devices
section cameras
dumpsys media.camera | head -160
ls -l /dev/video* /dev/media* 2>/dev/null
section audio
cat /proc/asound/cards
dumpsys audio | head -100
section storage
ls -l /sys/class/block
ls -l /sys/bus/pci/devices
section rtc_fan_led
for rtc in /sys/class/rtc/rtc*; do
    printf '%s ' "$rtc"
    cat "$rtc/name" "$rtc/date" "$rtc/time" 2>/dev/null
done
for hw in /sys/class/hwmon/hwmon*; do
    printf '%s ' "$hw"
    cat "$hw/name" "$hw/pwm1" 2>/dev/null
done
ls -l /sys/class/leds
section thermal
for zone in /sys/class/thermal/thermal_zone*; do
    printf '%s ' "$zone"
    cat "$zone/type" "$zone/temp" 2>/dev/null
done
section recent_kernel_errors
dmesg | grep -i -E 'fail|error|timeout|denied' | tail -100
printf '\nDiagnostics completed; enumeration is not a functional acceptance test.\n'
