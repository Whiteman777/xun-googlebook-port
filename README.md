# Redmi Pad SE (`xun`) — Googlebook OS / Android 17 Desktop port

Research notes, tooling and kernel work for running **Android 17 desktop / Googlebook OS** on the
Xiaomi Redmi Pad SE 11" (`xun`, Qualcomm **SM6225 / Snapdragon 680**, Cortex‑A73 + A53,
**ARMv8.0**, 8 GB, eMMC).

This repo is **source/docs only** — no proprietary images, APKs, JARs or keys. All build/flash
inputs are bring‑your‑own (Google/Xiaomi/LINEAGE). See `docs/ARTIFACTS.md` for download URLs/hashes.

> **Status: not booting as full Googlebook.** The AOSP/emulator desktop hybrid was built and
> flashed but bootlooped on the vendor/kernel compatibility gap. The device is currently on
> **LineageOS 22.2 (Android 15)**. See [`docs/CURRENT-PROBLEM.md`](docs/CURRENT-PROBLEM.md).

## Current problem (short)
1. **ISA wall:** mica/quartz (real Googlebook) userspace has **dense unguarded LSE + LDAPR**
   (init: 282 unguarded LSE). xun is ARMv8.0 (no LSE) → SIGILL. Quartz is *byte‑identical* to mica,
   so switching donor does not help. Only the AOSP **emulator image** is v8.0‑safe (guarded LSE).
2. **Vendor/HAL gap:** mica's framework waits on Googlebook laptop services (`ISuperPartitionUtils`,
   VPD, GSC/Trusty KeyMint/Gatekeeper, ChromeOS EC, X1E sensors, boot HAL) that xun's Qualcomm A15
   vendor lacks, and it expects composer3/drm_hwcomposer+minigbm vs xun's HIDL composer 2.x + kgsl.
3. **APEX signatures:** runtime `libc`/`linker64` live in `com.android.runtime.apex`; disabling
   dm‑verity does not bypass `apexd` verification.
4. **No observability:** no UART; ABL wipes pstore/ramoops; only `minidump` on kernel panic.

Android 17 itself **does** run on xun's vendor (LineageOS 24 / crDroid 17 device trees exist).

## Docs
| Doc | Contents |
|---|---|
| [`docs/CURRENT-PROBLEM.md`](docs/CURRENT-PROBLEM.md) | the current blockers + what was tried |
| [`docs/FINDINGS.md`](docs/FINDINGS.md) | ISA scan evidence (mica/quartz vs emulator), hybrid results |
| [`docs/HARDWARE.md`](docs/HARDWARE.md) | verified xun hardware facts (from adb) |
| [`docs/LSE-EMULATION.md`](docs/LSE-EMULATION.md) | `lse_emu` design, traps, run‑ahead, rewriter caveats |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | the possible paths and their status |
| [`docs/DEBUG-logging.md`](docs/DEBUG-logging.md) | logfs / minidump / pstore_blk channels |
| [`docs/CHECKPOINT.md`](docs/CHECKPOINT.md) | 6.18 kernel port notes |
| [`docs/PROMPT.md`](docs/PROMPT.md) | full project handoff |
| [`docs/LINKS.md`](docs/LINKS.md) | catalog of every relevant project/ROM/GSI |
| [`docs/ARTIFACTS.md`](docs/ARTIFACTS.md) | input download URLs + hashes (not the files) |

## Contents
- `kernel/` — 5.15.178 LSE/LDAPR trap emulator (`lse_emu.c/.h`), 6.18 LL/SC variant, patch hook notes.
- `scripts/` — emulator‑base + mica‑Java hybrid builder (`hybrid/build.py`), APK re‑signer
  (`resign.py`, `force_sign.py`), install/flash/repack/rollback, DSU assembly, QEMU disk builder.
- `build/` — `file_contexts` / `fs_config` used to rebuild labelled ext4 images.
- `audit/` — VINTF manifest/compat snapshots from the analysis.
- `tooling/isascan.py` — the ARMv8.1+ / guarded‑LSE scanner behind `docs/FINDINGS.md`.

## Using the tools (host: Linux x86_64)
Python 3.11+, `debugfs`/`e2fsck`, `erofs-utils`, `lpmake`, `avbtool`, Android `apksigner`/`zipalign`,
`llvm-objdump`. Each script documents its inputs at the top. **Never flash blind on xun** — only
`minidump` is readable; keep the LineageOS restore chain (see `scripts/a17build/restore-lineage.sh`).

## Paths forward
See [`docs/ROADMAP.md`](docs/ROADMAP.md). In short: a **LineageOS 24 (A17) GSI**, a **crDroid 17 /
LineageOS 23–24 device build**, or a full Googlebook image (requires a device‑specific Qualcomm
vendor port — not attempted).

## Credits / prior art (not vendored — see `docs/LINKS.md`)
`icepcp/gbos-duet`, `Giovix64/googlebook-nabu`, `saksham-991/googlebookos-uke`,
`danbyumagic/AluminumDSU`, `KadirJeager/googlebook-os-t870`, `bangprovn/googlebookos-tb710fu`,
`NORD-LABS/gbos-tremont`, `NotSusmuel/crdroid_xun_manifest`, `robsonsilv4/lineageos-xun-ota`,
`eyzner/LineageOS-GSI`, `kkhunter2/lineage_gsi`, `mateusseiboth/android_vendor_pc_ui`.

## License
Our scripts/notes: MIT (see `LICENSE`). Third‑party projects keep their own licenses; this repo
does not redistribute Google/Samsung/Xiaomi proprietary binaries.