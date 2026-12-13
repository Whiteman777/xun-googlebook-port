#!/bin/bash
set -e
S=${1:-<serial>}
W=/home/whiteman/outputs/googlebook-xun/work
cd "$W"
echo "=== A17-desktop flash (boot A + vbmeta_system A + super) ==="
fastboot -s $S flash boot_a a17build/boot-a17emu.img
fastboot -s $S flash vbmeta_system_a a17build/vbmeta_system-a17.img
fastboot -s $S flash super a17build/super-a17.img
fastboot -s $S set_active a
fastboot -s $S reboot
