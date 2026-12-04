#!/bin/bash
# Package the images already staged by mkimage.sh; does not flash hardware.
set -eo pipefail
SDK="$(realpath "${1:-.}")"
PACK="$SDK/RKTools/linux/Linux_Pack_Firmware/rockdev"
IMAGE="$SDK/rockdev/Image-rk3576_cm5"
for name in MiniLoaderAll.bin parameter.txt uboot.img boot.img recovery.img super.img dtbo.img vbmeta.img; do
    test -s "$IMAGE/$name" || { echo "Missing image: $IMAGE/$name" >&2; exit 1; }
done
# Store an expanded super image in the upgrade package, so flashing does not
# depend on the host upgrade tool's handling of Android sparse chunks.
SUPER_MAGIC="$(od -An -tx4 -N4 "$IMAGE/super.img" | tr -d ' \n')"
if [ "$SUPER_MAGIC" = ed26ff3a ]; then
    RAW_SUPER="$(mktemp "$IMAGE/super-raw.XXXXXX")"
    "$SDK/out/host/linux-x86/bin/simg2img" "$IMAGE/super.img" "$RAW_SUPER"
    mv "$RAW_SUPER" "$IMAGE/super.img"
fi
cd "$PACK"
STAGE="$(mktemp -d cm5-pack.XXXXXX)"
# afptool requires relative paths. Keep both its input list and its embedded
# package-file in this isolated directory, avoiding the vendor's stale template.
for part in "$IMAGE"/*; do
    case "$(basename "$part")" in update.img|package-file) continue ;; esac
    ln -s "$part" "$STAGE/$(basename "$part")"
done
./gen-package-file.sh "$STAGE" |
    sed "s|^package-file[[:space:]].*|package-file\t$STAGE/package-file|" > "$STAGE/package-file"
./afptool -pack ./ "$STAGE/firmware.img" "$STAGE/package-file"
./rkImageMaker -RK3576 "$STAGE/MiniLoaderAll.bin" "$STAGE/firmware.img" \
    "$STAGE/update.img" -os_type:androidos -storage:emmc
cp "$STAGE/update.img" "$IMAGE/update.img"
cp "$STAGE/package-file" "$IMAGE/package-file"
rm -f "$STAGE/firmware.img" "$STAGE/update.img" "$STAGE/package-file"
find "$STAGE" -maxdepth 1 -type l -delete
rmdir "$STAGE"
sha256sum "$IMAGE/update.img"
