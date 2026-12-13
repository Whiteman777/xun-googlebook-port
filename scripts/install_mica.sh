#!/usr/bin/env bash
# Plan A (nabu-style): Googlebook's OWN matched vendor+system (mica) + xun 209+LSE kernel.
# Flash from bootloader fastboot. super is physical; boot chain is slot A.
set -euo pipefail
W=/home/whiteman/outputs/googlebook-xun/work
SERIAL=${SERIAL:-<serial>}
KIMG=$W/kernel209/src/arch/arm64/boot/Image
cd "$W"

echo "== rebake boot (209+LSE kernel, verbose console for ramoops capture) =="
mkbootimg --header_version 4 --os_version 15.0.0 --os_patch_level 2026-10 \
  --kernel "$KIMG" --ramdisk "$W/lboot/ramdisk" \
  --cmdline 'androidboot.selinux=permissive loglevel=7 ignore_loglevel' -o "$W/boot-gb.img" >/dev/null
avbtool add_hash_footer --image "$W/boot-gb.img" --partition_name boot \
  --partition_size 134217728 --key "$W/testkey_rsa2048.pem" --algorithm SHA256_RSA2048 >/dev/null
ls -l "$W/boot-gb.img"

echo "== flash super-mica (replaces whole super, both slots) =="
fastboot -s $SERIAL flash super "$W/super-mica.img" 2>&1 | tail -2

echo "== slot A chain =="
fastboot -s $SERIAL flash boot_a        "$W/boot-gb.img"                          2>&1 | tail -1
fastboot -s $SERIAL flash init_boot_a   "$W/lineage-xun/out2/init_boot.img"       2>&1 | tail -1
fastboot -s $SERIAL flash vendor_boot_a "$W/lineage-xun/out/vendor_boot.img"      2>&1 | tail -1
fastboot -s $SERIAL flash dtbo_a        "$W/lineage-xun/out2/dtbo.img"            2>&1 | tail -1
fastboot -s $SERIAL --disable-verity --disable-verification flash vbmeta_a        "$W/vbmeta-gb.img"        2>&1 | tail -1
fastboot -s $SERIAL --disable-verity --disable-verification flash vbmeta_system_a "$W/vbmeta_system-gb.img" 2>&1 | tail -1

echo "== activate A + reboot =="
fastboot -s $SERIAL set_active a 2>&1 | tail -1
fastboot -s $SERIAL reboot      2>&1 | tail -1
