# Links — Googlebook OS and xun ecosystem

## Official Googlebook OS
- Recovery catalog: `https://dl.google.com/dl/edgedl/device/recovery/production_recovery.json`
- Boards: `lapis` (x86), `mica` (Dell XPS, ARM64), `moonstone`, `quartz` (HP 14, ARM64), `ruby` (x86).
- Latest: mica/quartz/moonstone `17068098_CL3B.260622.301.R2`; lapis `16833189_CL3B.260622.286.R2`.

## Googlebook OS ports (reference implementations)
- `icepcp/gbos-duet` — Lenovo Duet MT8183 (A73/A53): emulator base + mica Java hybrid.
- `Giovix64/googlebook-nabu` — Xiaomi Pad 5 SM8150: GKI 6.12 + mainline drivers + Turnip.
- `saksham-991/googlebookos-uke` — Xiaomi Pad 7: DSU GSI.
- `danbyumagic/AluminumDSU` — OnePlus Pad Go 2: DSU/GSI toolkit + ISA analysis.
- `KadirJeager/googlebook-os-t870` — Galaxy Tab S7 SM8250: mica on LineageOS vendor.
- `bangprovn/googlebookos-tb710fu` — Lenovo TB710FU: mica on 6.1 vendor kernel.
- `NORD-LABS/gbos-tremont` — Intel Jasper Lake: kernel `#UD` ISA emulator (run‑ahead).
- `Inderix/googlebook-x13s` — quartz on Lenovo ThinkPad X13s (Snapdragon 8cx Gen 3).
- `alesimula/project-churro`, `linuxkid473/gbos-x86`, `danbyumagic/gbrunch` — x86.
- `Mhsbrian/OpenBook`, `grayawa/gaokun-googlebook-os` — source/BYO toolkits.

## xun (Redmi Pad SE) ROMs & trees
- IrawansProjekt (SourceForge) — `sourceforge.net/projects/irawansprojekt/files/xun/`:
  A16 LineageOS 23.0, **Project Mica QPR1 (GAPPS)**, crDroid 12.5, LunarisAOSP 3.7, AxionAOSP,
  A15 LineageOS 22.x, DerpFest, YAAP, PixelOS.
- `robsonsilv4/lineageos-xun-ota` — LineageOS 22.2 OTA (the current ROM).
- `NotSusmuel/crdroid_xun_manifest` — crDroid **17.0 (A17)** full build set (cameras working).
- `Xiaomi-Redmi-Pad-SE-Resources/*` — device/vendor/kernel/common trees (lineage‑23.x, pixelos, yaap).
- `sm6225-515-developments/android_device_xiaomi_xun` — lineage‑23.1 tree.
- Recoveries: `NotSusmuel/custom_recovery_tree_xiaomi_xun` (OrangeFox), TWRP trees by
  `boedhack99`, `zhantech`, `mujianwu`, `lwdshuai`.

## GSIs
- `eyzner/LineageOS-GSI` — LineageOS 24.0 (Android 17) arm64 GSI.
- `kkhunter2/lineage_gsi` — LineageOS 23.2 (Android 16 QPR2) arm64 GSI.
- `MisterZtr/LineageOS_gsi` — upstream Lineage GSI.

## Desktop / UI
- `mateusseiboth/android_vendor_pc_ui` — Googlebook‑style desktop for LineageOS 24 (A17).
- `phhusson`/`TrebleDroid` — GSI base projects.

## GApps
- `MindTheGapps/16.0.0-arm64` — Android 16 (`MindTheGapps-16.0.0-arm64-*.zip`, ~500 MB).
- `MindTheGapps/17.0.0-arm64` — Android 17 (~519 MB).

## Windows / Linux
- `Ariefrisn/xun-woa-ars-project` — Windows 11 ARM64 + dual‑boot studio.
- SourceForge: `sourceforge.net/projects/xun-ars-project/files/WOA/` (9.0 GB).
- Mainline Linux xun: `xushengfeng/redmi_pad_se_xun_linux`, `shaka456/…`,
  `EngenhariaDPG/linux-redmi-pad-se`.

## Pixel / One UI (separate)
- `Theimposter65/pixel-oneui9-port-kit` — One UI 9 (S921B) → Pixel Tensor porting kit.
- `LineageOS/android_device_google_panther` — official Pixel 7 trees (through lineage‑24.0/A17).

## Tools
- `topjohnwu/samloader-rs` — Samsung FUS firmware download.
- `bkerler/edl` — Qualcomm EDL (9008) rescue.