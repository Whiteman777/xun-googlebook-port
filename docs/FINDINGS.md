# Findings — ISA scans and hybrid results

## Donor identity
- **mica** = Dell XPS Googlebook; **quartz** = HP Googlebook 14. Latest catalog build for both:
  `17068098_CL3B.260622.301.R2` (Android 17, SDK 37.1).
- **mica and quartz share the same system binaries** (SHA‑256 identical `init`, `libhwui.so`, …).
  Only the vendor differs. So "quartz is baseline ARMv8‑A" (AluminumDSU) is true for **SVE/PAC**
  only — **LSE is still unguarded**.

## ISA scan (llvm‑objdump + guard detection, `tooling/isascan.py`)
| binary | LSE total | unguarded | guarded | LDAPR | MTE | MOPS | dotprod | SVE | PAuth |
|---|---|---|---|---|---|---|---|---|---|
| mica/quartz init | 286 | 282 | 4 | 107 | | | | 0 | 0 |
| mica/quartz linker64 | 597 | 587 | 10 | 350 | 23 | 6 | | 0 | 0 |
| mica/quartz libc.so | 238 | 230 | 8 | 126 | 40 | 6 | 4 | 0 | 0 |
| mica/quartz libhwui.so | 10,817 | 10,734 | 83 | 1,226 | | | 2 | 0 | 0 |
| servicemanager | 6 | 6 | 0 | | | | | | |

The **emulator image** (`sdk_gdesktop_arm64`, CLE3.260929.007) is fully guarded:
| binary | LSE guarded | unguarded |
|---|---|---|
| init | 14 | 0 |
| linker64 | 27 | 0 |
| libc.so | 22 | 0 |
| servicemanager | 2 | 0 |

→ **The emulator image is the only v8.0‑safe Googlebook‑class userspace.** (gbos-duet targets
MT8183 = A73/A53, the same cores, and uses this image as the native layer.)

## Other checked facts
- **No `LDAPUR/STLUR/ST<op>`/PAuth** in quartz `init`/`linker64`/`libc`/`libhwui`/`bootstrap` — the
  `lse_emu` LSE+LDAPR coverage is sufficient for the boot path. MTE/MOPS/dotprod are runtime‑dispatched
  by bionic (no HWCAP on A73/A53 → fallback).
- **`ro.build.type=user`** on mica/quartz; set `ro.debuggable=1` + `ro.adb.secure=0` for logs
  (AluminumDSU's sepolicy neverallow trap).
- **Composer:** mica needs composer3/drm_hwcomposer+minigbm; xun vendor is HIDL composer 2.x.
- **t870** precedent is Qualcomm but **A77/A55 (LSE‑capable)** — does not transfer the ISA fix.
- **gbos-tremont** (x86 Tremont) uses a kernel `#UD` emulator with **basic‑block run‑ahead (≤64 ops
  per trap)** — a proven design to reduce per‑trap cost for our `lse_emu`.