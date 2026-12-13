#!/usr/bin/env bash
# Arm a ONE-SHOT DSU boot (exactly one Googlebook boot, then auto-revert),
# or disable DSU entirely. Usage: ./arm_dsu.sh oneshot | disable | status
set -euo pipefail
M=/metadata/gsi/dsu

case "${1:-status}" in
oneshot)
  adb shell "cd $M && printf 0 > install_status && printf dsu > active && \
    printf system_gsi,userdata_gsi > lp_names && printf 1 > one_shot_boot && \
    mkdir -p dsu && printf /data/gsi/dsu/dsu > dsu/install_dir && \
    chcon u:object_r:gsi_metadata_file:s0 install_status active lp_names one_shot_boot dsu/install_dir 2>/dev/null; \
    sync; ls -laZ; echo '--- sizes ---'; wc -c install_status active lp_names one_shot_boot dsu/install_dir" ;;
disable)
  adb shell "cd $M && printf disabled > install_status && sync; cat install_status" ;;
status)
  adb shell "ls -laZ $M; echo '--- status ---'; cat $M/install_status 2>/dev/null" ;;
*)
  echo "usage: $0 oneshot|disable|status"; exit 1;;
esac