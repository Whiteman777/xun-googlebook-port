#!/usr/bin/env bash
# Flash a new boot_b and reboot. Keeps a rollback path (see rollback_boot.sh).
# Usage: ./flash_boot.sh <boot.img>
set -euo pipefail
SERIAL=<serial>
IMG="${1:?usage: $0 <boot.img>}"
[ -f "$IMG" ] || { echo "missing $IMG"; exit 1; }

echo "== reboot to bootloader =="
adb -s "$SERIAL" reboot bootloader || true
sleep 12
fastboot -s "$SERIAL" wait-for-device
fastboot -s "$SERIAL" getvar current-slot 2>&1 | tail -1

echo "== flash boot_b =="
fastboot -s "$SERIAL" flash boot_b "$IMG"
fastboot -s "$SERIAL" reboot
echo "flashed; waiting for device..."
sleep 20
adb -s "$SERIAL" wait-for-device
adb -s "$SERIAL" shell 'getprop ro.boot.slot_suffix; cat /proc/version; getprop sys.boot_completed' 2>&1