# Current problem — why full Googlebook OS does not boot on xun

Date: 2026‑12‑14. Device currently on **LineageOS 22.2** (robsonsilv4 build `…20261113_201507`).

## The four blockers

### 1. ISA wall (LSE)
The real Googlebook images **mica** (Dell XPS Googlebook) and **quartz** (HP Googlebook 14) ship
**byte‑identical system binaries** (e.g. `init` SHA‑256 `d83f095c72…`, `libhwui.so` `057ebf2e…`)
and contain **dense unguarded LSE + LDAPR**:

| binary | unguarded LSE | LDAPR | MTE | MOPS | dotprod |
|---|---|---|---|---|---|
| init | 282 | 107 | | | |
| linker64 | 587 | 350 | 23 | 6 | |
| libc.so | 230 | 126 | 40 | 6 | 4 |
| libhwui.so | 10,734 | 1,226 | | | 2 |

xun is **ARMv8.0** (no LSE/LDAPR) → `el0_undef` SIGILL at init. Quartz has **no SVE/PAC**
(AluminumDSU's limited scan), but it is *not* v8.0‑safe because of LSE. Only the AOSP **emulator
image** (`sdk_gdesktop_arm64`) is 100 % guarded (init 14 guarded / 0 unguarded) → v8.0‑safe.

### 2. Vendor / HAL gap
mica/quartz framework waits on Googlebook laptop services xun's Qualcomm A15 vendor lacks:
`com.google.android.desktop.ISuperPartitionUtils`, `vendor.google.desktop.vpd_executor`, GSC /
Trusty (KeyMint/Gatekeeper/Weaver), ChromeOS EC, X1E sensor hub, Googlebook boot HAL. Symptom:
system_server hangs at `DesktopRepairModeService` (boot phase 520) or later.

### 3. Display / composer
mica expects **composer3 + drm_hwcomposer + minigbm** (framework matrix level 202604). xun has
**HIDL composer 2.x + kgsl gralloc** (vendor API 202404). (Plain Android 17 accepts it; mica does not.)

### 4. APEX signature + no logs
`libc`/`linker64` are inside `com.android.runtime.apex`; `apexd` verifies APEX signatures separately
from dm‑verity. And there is **no readable boot log** on xun: no UART; ABL wipes pstore/ramoops;
only the `minidump` (kernel log) is readable after a panic.

## What was tried
- **Hybrid:** AOSP emulator base (v8.0‑safe) + mica Java layer (framework/*.jar, Titan SystemUI,
  SettingsGoogle, NexusLauncherRelease, overlays), all build‑key APKs re‑signed with AOSP test keys,
  `mac_permissions` rewritten, super repacked with xun vendor‑fix + dlkms. **Flashed → bootloop**,
  fell back to fastboot; restored to LineageOS.
- **LSE emulator kernel:** 5.15.178 trap emulator (`lse_emu.c`) for LSE/LDAPR (would be required to
  run mica/quartz natively; may be slow due to ~10k LSE sites in libhwui).

## What the evidence rules out
- "Switch to quartz" does **not** fix ISA (quartz == mica binaries, still LSE).
- `t870` (Qualcomm) does **not** prove xun: SM8250 = A77/A55 which **has LSE**.
- A naive static LSE→LL/SC rewriter is unsafe (register/x15‑x17 clobber, NZCV, data‑in‑.text,
  APEX re‑signing) — a binary‑recompiler‑grade project.

## What is left (viable)
See `ROADMAP.md`: LineageOS 24 (A17) GSI, crDroid 17 / LineageOS 23–24 device build, or the
proprietary‑free emulator‑base hybrid with the vendor port done properly.