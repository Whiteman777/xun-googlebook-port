#!/usr/bin/env bash
# Flash the gbos hybrid (emulator A17 desktop + mica Java layer) to xun.
set -e
S=${1:-<serial>}
W=/home/whiteman/outputs/googlebook-xun/work
cd "$W"
echo "== boot_a (stock 5.15 kernel + LSE emulator) + vbmeta_system_a (verity off) + super (hybrid) =="
fastboot -s $S flash boot_a          a17build/boot-a17emu.img
fastboot -s $S flash vbmeta_system_a a17build/vbmeta_system-a17.img
fastboot -s $S flash super           hybrid/out/super-hybrid.img
fastboot -s $S set_active a
fastboot -s $S reboot
