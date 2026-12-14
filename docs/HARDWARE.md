# Verified xun hardware (from the device, over adb)

| Item | Value |
|---|---|
| Model | Redmi Pad SE 11" — `23073RPBFG` (global) |
| SoC | Qualcomm **SM6225** (Snapdragon 680), 6 nm |
| CPU | 4× Cortex‑A73 @2.4 + 4× A53 @1.9 — **ARMv8.0‑A** (no LSE/RDM/CRC/dotprod/FP16/SVE) |
| GPU | Adreno 610 |
| RAM | 8 GB (MemTotal 7,875,724 kB) |
| Storage | 256 GB **eMMC** — `ro.boot.boot_devices = soc/4744000.sdhci`, `/dev/block/mmcblk0` |
| Display | 1200×1920, 90 Hz; `ro.surface_flinger.primary_display_orientation=ORIENTATION_180` |
| Touch | **FocalTech FT8203** (`/dev/input/event2`, name `fts_ts`) |
| Cameras | rear **GC08A3**, front **GC05A2** (`persist.vendor.camera.wide/front`) |
| Vendor base | Xiaomi HyperOS 2.0.209 / Android 15; vendor SDK **35**, `ro.board.api_level=202404` |
| Slots | A/B; currently LineageOS 22.2 (A15) on slot A |
| Serial | `<redacted>` |

Notes:
- FocalTech touch → touch works in mainline Linux **and** Windows‑on‑ARM.
- eMMC (SDHCI) is the storage path the Linux port was validated on.
- Pixel 7 used for comparison: `panther`, Tensor G2, official LineageOS 24 (A17) exists.