# Redmi Pad SE (`xun`) — Googlebook OS / Android 17 desktop port notes

Experimental research + tooling for running **Android 17 desktop / Googlebook OS** on the
Xiaomi Redmi Pad SE 11" (`xun`, Qualcomm **SM6225 / Snapdragon 680**, Cortex‑A73 + A53,
**ARMv8.0**, 8 GB, eMMC). This repo is the **source/scripts/notes** only — no proprietary
images, APKs or keys. Build/flash inputs are BYO from Google/Samsung/Xiaomi.

> Status: **not booting** as a full Googlebook image. The AOSP/emulator desktop hybrid was
> assembled and flashed but bootlooped on the vendor/kernel compatibility gap; the viable
> Android‑17 route found later is a **LineageOS 24 (Android 17) GSI** or a **crDroid 17
> device build**, optionally with the Googlebook‑style `vendor/pc/ui` desktop.

## Device facts (verified on hardware)
| | |
|---|---|
| SoC | SM6225 (Snapdragon 680), 4×A73 @2.4 + 4×A53 @1.9, Adreno 610 |
| ISA | **ARMv8.0‑A** — no LSE, no RDM/CRC/dotprod/FP16, no SVE |
| RAM / storage | 8 GB / 256 GB **eMMC** (`4744000.sdhci`, `mmcblk0`) |
| Panel / touch | 1200×1920 90 Hz; touch = **FocalTech FT8203** (`fts_ts`) |
| Cameras (stock) | rear GC08A3, front GC05A2 |
| Vendor base | Xiaomi HyperOS 2.0.209 / Android 15, vendor SDK 35, `ro.board.api_level=202404` |

## Key finding — the ISA wall is **LSE**, not SVE/PAC
The real Googlebook images (**mica** = Dell XPS Googlebook, **quartz** = HP Googlebook 14)
ship **byte‑identical system binaries** and are full of **unguarded LSE + LDAPR**:

| binary | unguarded LSE | LDAPR | MTE | MOPS | dotprod | SVE/PAC |
|---|---|---|---|---|---|---|
| `init` | 282 | 107 | | | | 0 |
| `linker64` | 587 | 350 | 23 | 6 | | 0 |
| `libc.so` | 230 | 126 | 40 | 6 | 4 | 0 |
| `libhwui.so` | 10,734 | 1,226 | | | 2 | 0 |

Quartz `init`/`libhwui.so` are **SHA‑256‑identical** to mica's, so switching the donor does
**not** remove the ISA wall. Only the AOSP **emulator image** (`sdk_gdesktop_arm64`) is
v8.0‑safe (100 % guarded LSE), which is why the hybrid uses it as the native layer.

`tooling/isascan.py` reproduces these counts (`llvm-objdump` + guard detection).

## What the full Googlebook image additionally needs (blockers)
1. **Vendor HAL gap** — mica/quartz framework waits on Googlebook laptop services
   (`ISuperPartitionUtils`, VPD, GSC/Trusty KeyMint/Gatekeeper, ChromeOS EC, X1E sensors,
   boot HAL). xun's Qualcomm A15 vendor has none → system_server hangs.
2. **Display/composer** — mica expects composer3/drm_hwcomposer+minigbm; xun has HIDL
   composer 2.x + kgsl.
3. **APEX signatures** — runtime `libc`/`linker64` live in `com.android.runtime.apex`; dm‑verity
   off does not bypass `apexd` verification.
4. **No observability** — no UART; ABL wipes pstore/ramoops; only `minidump` on panic.

Android 17 itself **does** run on xun's vendor (LineageOS 24 / crDroid 17 device trees exist),
because it is built for that vendor and doesn't require the Googlebook services.

## Contents
- `kernel/lse_emu.c`, `lse_emu.h` — 5.15.178 kernel LSE/LDAPR trap emulator (hooks `do_el0_undef`).
- `kernel/lse_emulate_6.18.c` — LL/SC (ldxr/stlxr) variant for a 6.18 kernel.
- `scripts/hybrid/` — emulator‑base + mica‑Java hybrid builder (`build.py`), APK re‑signer
  (`resign.py`, `force_sign.py`), flash script.
- `scripts/` — kernel build, DSU/GSI assembly, boot repack, restore helpers.
- `scripts/qemu/mkdisk.sh` — QEMU disk builder (boot the image on `-cpu cortex-a72`/`a53`).
- `docs/PROMPT.md` — full handoff/context. `docs/DEBUG-logging.md`, `docs/CHECKPOINT.md` —
  logging channels and the 6.18 port notes.
- `audit/` — VINTF manifest/compat snapshots used during analysis.
- `build/` — `file_contexts` / `fs_config` used to rebuild ext4 images with labels.

## Using the tools
Host (Linux x86_64): Python 3.11+, `debugfs`/`e2fsck`, `erofs-utils`, `lpmake`, `avbtool`,
Android `apksigner`/`zipalign`, `llvm-objdump`. See each script's header. **Never flash
blind** — on xun only `minidump` (kernel panic) is readable; keep a known‑good LineageOS
restore chain.

## Viable paths forward
1. **LineageOS 24 (Android 17) arm64 GSI** — prebuilt, flash to `system` via fastbootd (quick test).
2. **crDroid 17 / LineageOS 24 device build for xun** — native Android 17 with working
   touch/Wi‑Fi/audio/cameras (verified by other porters); add Googlebook‑style desktop with
   `vendor/pc/ui` (`android_vendor_pc_ui`).
3. Full Googlebook image = a device‑specific Qualcomm vendor port (weeks; not attempted).

## Credits
Prior art / references (not vendored here): `icepcp/gbos-duet`, `Giovix64/googlebook-nabu`,
`KadirJeager/googlebook-os-t870`, `danbyumagic/AluminumDSU`, `saksham-991/googlebookos-uke`,
`NotSusmuel/crdroid_xun_manifest`, `eyzner/LineageOS-GSI`, `mateusseiboth/android_vendor_pc_ui`.

## License
Scripts/notes here are provided as‑is for research. Third‑party projects retain their own
licenses; this repo does not redistribute proprietary Google/Samsung/Xiaomi binaries.