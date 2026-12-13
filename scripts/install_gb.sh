#!/usr/bin/env bash
# Install Googlebook (mica system + 209 xun vendor + LSE kernel) into slot A.
# Runs from bootloader fastboot (super is a physical partition).
set -euo pipefail
W=/home/whiteman/outputs/googlebook-xun/work
SERIAL=<serial>
KIMG=$W/kernel209/src/arch/arm64/boot/Image
cd "$W"
[ -f "$KIMG" ] || { echo "missing $KIMG (kernel build not finished)"; exit 1; }

echo "== repack boot (our 209+LSE kernel) =="
mkbootimg --header_version 4 --os_version 15.0.0 --os_patch_level 2026-10 \
  --kernel "$KIMG" --ramdisk "$W/lboot/ramdisk" --cmdline 'androidboot.selinux=permissive loglevel=7' -o "$W/boot-gb.img" >/dev/null
ls -l "$W/boot-gb.img"

echo "== device =="
fastboot -s $SERIAL getvar current-slot 2>&1 | tail -1

echo "== flash super (this replaces the whole super, both slots) =="
fastboot -s $SERIAL flash super "$W/super-gb.img" 2>&1 | tail -3

echo "== flash slot A boot chain =="
fastboot -s $SERIAL flash boot_a "$W/boot-gb.img" 2>&1 | tail -1
fastboot -s $SERIAL flash vendor_boot_a "$W/lineage-xun/out/vendor_boot.img" 2>&1 | tail -1
fastboot -s $SERIAL --disable-verity --disable-verification flash vbmeta_a "$W/vbmeta-gb.img" 2>&1 | tail -1
fastboot -s $SERIAL --disable-verity --disable-verification flash vbmeta_system_a "$W/vbmeta_system-gb.img" 2>&1 | tail -1

echo "== activate A + reboot =="
fastboot -s $SERIAL set_active a 2>&1 | tail -1
fastboot -s $SERIAL reboot 2>&1 | tail -1