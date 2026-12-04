#!/system/bin/sh
# One-time userdebug/eng provisioning. Do not use this in a production user build.
# The ordinary application retains its upstream F-Droid signature and app UID.
set -eu
export PATH=/system/bin:/system_ext/bin:/vendor/bin
PKG=cu.axel.smartdock
HOME_COMPONENT=$PKG/.activities.LauncherActivity
DOCK_COMPONENT=$PKG/.services.DockService
CONFIG=${CM5_DESKTOP_CONFIG:-/system_ext/etc/cm5-desktop}
STATE=${CM5_DESKTOP_STATE:-/data/system/cm5-desktop}
APP_DIR=/data/user/0/$PKG
PREF_DIR=$APP_DIR/shared_prefs
PREF_FILE=$PREF_DIR/${PKG}_preferences.xml

case "$(getprop ro.build.type)" in userdebug|eng) ;; *) exit 0 ;; esac
[ ! -f "$STATE/initialized-v1" ] || exit 0
[ -d "$APP_DIR" ] || exit 1
[ -f "$CONFIG/preferences.xml" ] || exit 1
cmd package path "$PKG" | /system/bin/grep -q '^package:'
mkdir -p "$STATE"
chmod 0700 "$STATE"

# Keep backups and preserve any existing app preferences (including an OTA upgrade).
if [ ! -f "$STATE/settings-before.txt" ]; then
    settings list global > "$STATE/settings-before.txt"
    settings --user 0 list secure >> "$STATE/settings-before.txt"
    cmd package resolve-activity --brief -a android.intent.action.MAIN \
        -c android.intent.category.HOME >> "$STATE/settings-before.txt"
    chmod 0600 "$STATE/settings-before.txt"
fi
if [ ! -f "$PREF_FILE" ]; then
    am force-stop --user 0 "$PKG"
    APP_UID=$(stat -c %u "$APP_DIR")
    case "$APP_UID" in ''|*[!0-9]*) exit 1 ;; esac
    [ "$APP_UID" -ge 10000 ] || exit 1
    mkdir -p "$PREF_DIR"
    cp "$CONFIG/preferences.xml" "$PREF_FILE"
    chown "$APP_UID:$APP_UID" "$PREF_DIR" "$PREF_FILE"
    chmod 0700 "$PREF_DIR"
    chmod 0600 "$PREF_FILE"
    restorecon -RF "$PREF_DIR"
fi

for op in SYSTEM_ALERT_WINDOW GET_USAGE_STATS WRITE_SETTINGS; do
    cmd appops set --user 0 "$PKG" "$op" allow
done
pm grant --user 0 "$PKG" android.permission.WRITE_SECURE_SETTINGS
settings put global enable_freeform_support 1
settings put global force_resizable_activities 1
settings --user 0 put system accelerometer_rotation 0
settings --user 0 put system user_rotation 0

SERVICES=$(settings --user 0 get secure enabled_accessibility_services)
case "$SERVICES" in null) SERVICES= ;; esac
case ":$SERVICES:" in
    *":$DOCK_COMPONENT:"*) ;;
    *) SERVICES=${SERVICES:+$SERVICES:}$DOCK_COMPONENT ;;
esac
settings --user 0 put secure enabled_accessibility_services "$SERVICES"
settings --user 0 put secure accessibility_enabled 1
cmd overlay enable-exclusive --user 0 --category com.android.internal.systemui.navbar.gestural
cmd package set-home-activity --user 0 "$HOME_COMPONENT"

# Only record success after checking the binder-backed settings were applied.
[ "$(settings get global enable_freeform_support)" = 1 ]
[ "$(settings --user 0 get secure accessibility_enabled)" = 1 ]
cmd package resolve-activity --user 0 --brief -a android.intent.action.MAIN \
    -c android.intent.category.HOME | /system/bin/grep -q 'cu.axel.smartdock'
date -u > "$STATE/initialized-v1"
chmod 0600 "$STATE/initialized-v1"
log -t CM5Desktop 'First-boot desktop setup completed; subsequent boots preserve user choices.'
am start --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME
