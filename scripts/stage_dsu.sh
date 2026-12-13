#!/usr/bin/env bash
# Stage the Googlebook GSI via the Dynamic System Update installer.
set -euo pipefail
ROOT=/home/whiteman/outputs/googlebook-xun/work
IMG="$ROOT/gsi.img"
SIZE=$(stat -c '%s' "$IMG")
UD=17179869184   # 16 GiB userdata for the DSU
DEV="${1:-/storage/emulated/0/Download/gsi.img}"

echo "system size = $SIZE"
adb shell "setprop persist.sys.fflag.override.settings_dynamic_system true"
adb shell "settings put global settings_dynamic_system true" 2>/dev/null || true
echo "== start DSU install =="
adb shell "am start-activity -n com.android.dynsystem/com.android.dynsystem.VerificationActivity \
  -a android.os.image.action.START_INSTALL \
  -d 'file://$DEV' \
  --el KEY_USERDATA_SIZE $UD --el KEY_SYSTEM_SIZE $SIZE" 2>&1 | tail -3

echo "== watching /data/gsi/dsu (up to ~10 min) =="
for i in $(seq 1 60); do
  sleep 10
  st=$(adb shell 'cat /metadata/gsi/dsu/install_status 2>/dev/null; echo -n "/"; ls /data/gsi/dsu 2>/dev/null | tr "\n" " "' 2>/dev/null | tr -d '\r')
  echo "t=$((i*10))s state=$st"
  case "$st" in *system_gsi*|*ok*|*"0"*) echo "staged"; break;; esac
done
adb shell 'ls -la /metadata/gsi/dsu /data/gsi/dsu /data/gsi/dsu/dsu 2>/dev/null'