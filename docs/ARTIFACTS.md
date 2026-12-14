# Artifacts — input URLs + hashes (files are NOT in this repo)

> Proprietary images (Google/Xiaomi/Samsung) are bring‑your‑own. Below is what the analysis used,
> so a build can be reproduced. Hashes are for verification when available.

## Googlebook OS (mica / quartz)
- Catalog: `https://dl.google.com/dl/edgedl/device/recovery/production_recovery.json`
- mica: `https://dl.google.com/device/recovery/mica-user/<build>/recovery.zip`
  - `17068098` (`CL3B.260622.301.R2`) — latest, used for the ISA scan
  - `16833189` (`CL3B.260622.286.R2`)
- quartz: `https://dl.google.com/device/recovery/quartz-user/17068098/recovery.zip`
  - system binaries are byte‑identical to mica (see `FINDINGS.md`).

## AOSP Android 17 desktop emulator image
- SDK package: `system-images;android-37.1;android-desktop;arm64-v8a`
- Build: `sdk_gdesktop_arm64-userdebug` `CLE3.260929.007`
- SHA‑1 (package): `b8e59fe54758fcdb1d97f0910ec67b55484a8d47`
- Contains `kernel-ranchu`, `ramdisk.img`, `system.img` (super), `vendor.img`, `encryptionkey.img`.

## LineageOS 22.2 for xun (current device ROM)
- OTA JSON: `https://raw.githubusercontent.com/robsonsilv4/lineageos-xun-ota/main/xun.json`
- Build: `lineage-22.2-20261113_201507-UNOFFICIAL-xun.zip`, size 1,095,224,805 B
- SHA‑256: `a73c79a85c561fa9f13590db52d22f1b26194003aa85df00721c53e78a946a39`
- URL: `https://github.com/robsonsilv4/lineageos-xun-ota/releases/download/xun-20261113_201507/lineage-22.2-20261113_201507-UNOFFICIAL-xun.zip`

## AOSP public test keys (for re‑signing)
- `https://android.googlesource.com/platform/build/+/refs/heads/main/target/product/security/<name>.{pk8,x509.pem}?format=TEXT`
- names: `platform`, `shared`, `media`, `testkey` (base64‑decode the response).
- ⚠️ The project’s local `testkey_rsa2048.pem` is a **private** AVB key and is deliberately excluded.

## GApps
- MindTheGapps 16: `https://github.com/MindTheGapps/16.0.0-arm64/releases`
- MindTheGapps 17: `https://github.com/MindTheGapps/17.0.0-arm64/releases`

## Toolchain used
- Clang: `clang-r450784e` (5.15.178 kernel build) and AOSP clang r584948c for experiments.
- Linux 7.2.1/6.18 trees for the port references (see `CHECKPOINT.md`).