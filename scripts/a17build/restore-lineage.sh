#!/bin/bash
set -e
S=${1:-<serial>}
W=/home/whiteman/outputs/googlebook-xun/work
cd "$W"
echo "=== restore LineageOS ==="
fastboot -s $S flash boot_a lineage-xun/out/boot.img
fastboot -s $S flash init_boot_a lineage-xun/out2/init_boot.img
fastboot -s $S flash vendor_boot_a lineage-xun/out/vendor_boot.img
fastboot -s $S flash dtbo_a lineage-xun/out2/dtbo.img
fastboot -s $S flash vbmeta_a lineage-xun/out/vbmeta.img
fastboot -s $S flash vbmeta_system_a lineage-xun/out/vbmeta_system.img
fastboot -s $S flash super super-lineage.img
fastboot -s $S set_active a
fastboot -s $S reboot
