#!/bin/bash
# Invoke from the Android SDK root; requires the matching licensed RKAIQ inputs.
set -eo pipefail
SDK="$(pwd -P)"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
: "${CM5_BUILDROOT_RKAIQ:?Set CM5_BUILDROOT_RKAIQ to the matching Buildroot rkaiq source directory}"
export CM5_ISP_BOOTSTRAP=true
source build/envsetup.sh >/dev/null
lunch rk3576_cm5-userdebug
make -j"${JOBS:-8}" librkaiq librkisp
python3 "$HERE/build-port.py" --sdk "$SDK" --rkaiq-source "$CM5_BUILDROOT_RKAIQ" \
    --work "${CM5_ISP_WORK:-$SDK/out/cm5-buildroot-isp}" --jobs "${JOBS:-8}"
