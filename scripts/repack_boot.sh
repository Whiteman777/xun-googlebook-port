#!/usr/bin/env bash
# Repack MicaOS boot.img with the newly built kernel Image.
# Usage: ./repack_boot.sh <path-to-Image> [out.img]
set -euo pipefail
ROOT=/home/whiteman/outputs/googlebook-xun/work
IMG="${1:?usage: $0 <Image> [out.img]}"
OUT="${2:-$ROOT/boot-new.img}"
ORIG=~/xun/micaa/boot.img

command -v mkbootimg >/dev/null || { echo "mkbootimg missing"; exit 1; }
[ -f "$IMG" ] || { echo "no image: $IMG"; exit 1; }
[ -f "$ORIG" ] || { echo "no stock boot: $ORIG"; exit 1; }

mkdir -p "$ROOT/boot"
unpack_bootimg --boot_img "$ORIG" --out "$ROOT/boot/" --format mkbootimg >/dev/null
# args from unpack: --header_version 4 --os_version 16.0.0 --os_patch_level 2025-09 --cmdline ''
mkbootimg --header_version 4 --os_version 16.0.0 --os_patch_level 2025-09 \
	--kernel "$IMG" --ramdisk "$ROOT/boot/ramdisk" --cmdline '' -o "$OUT"

echo "built $OUT"
ls -lh "$OUT"
echo "--- verify header ---"
unpack_bootimg --boot_img "$OUT" --format info 2>/dev/null | grep -E "kernel size|ramdisk size|header version|os version|cmdline"