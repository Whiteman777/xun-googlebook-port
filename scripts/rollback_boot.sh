#!/usr/bin/env bash
# Restore the backed-up MicaOS boot_b (recovery from a bad kernel).
set -euo pipefail
SERIAL=<serial>
ROOT=/home/whiteman/outputs/googlebook-xun/work
IMG="$ROOT/backup/boot_b.img"
[ -f "$IMG" ] || { echo "missing backup $IMG"; exit 1; }

adb -s "$SERIAL" reboot bootloader || true
sleep 12
fastboot -s "$SERIAL" wait-for-device
echo "== restore boot_b =="
fastboot -s "$SERIAL" flash boot_b "$IMG"
fastboot -s "$SERIAL" reboot
echo "restored; waiting for device..."
sleep 20
adb -s "$SERIAL" wait-for-device
adb -s "$SERIAL" shell 'getprop sys.boot_completed; cat /proc/version' 2>&1