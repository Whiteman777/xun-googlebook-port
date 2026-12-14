# Roadmap / paths and status

| Path | What you get | Status | Effort |
|---|---|---|---|
| **mica/quartz native** | real Googlebook OS (Titan UI) | ❌ blocked: LSE ISA + vendor/HAL gap + composer3 + APEX | months (vendor port) |
| **Emulator-base hybrid** | AOSP A17 desktop + mica Java/UI | ⚠️ built + flashed, **bootlooped** on vendor gap | medium; needs vendor work |
| **LineageOS 24 (A17) GSI** | native A17, generic | ✅ prebuilt (`eyzner/LineageOS-GSI`) | flash (fastbootd/DSU) |
| **LineageOS 23.2 (A16 QPR2) GSI** | native A16 QPR2 | ✅ prebuilt (`kkhunter2/lineage_gsi`) | flash |
| **crDroid 17 (A17) device build** | native A17 with xun HALs + cameras | ✅ source trees (`NotSusmuel`) — build required | big build |
| **LineageOS 23.1/23.2 (A16 QPR1/2)** | native A16, xun‑tuned | source trees only | big build |
| **Project Mica QPR1** (A16 QPR1, GAPPS) | prebuilt A16+GApps | ✅ (IrawansProjekt) | flash |
| **AviumUI 16.2.0 GMS** (A16 QPR2) | prebuilt A16+Google, sidebar/freeform UI | ✅ (unofficial) | flash |
| **Googlebook desktop UI** | Googlebook look on Lineage 24 | source (`android_vendor_pc_ui`) | build |
| **Windows 11 ARM64** | Windows | ✅ (`xun-woa-ars-project`) | ~9 GB, Win‑only installer |
| **Mainline Linux** | GNOME/Plasma desktop | ✅ (separate project) | build |

## Recommended order
1. **DSU‑test a LineageOS GSI** (A16 QPR2 or A17) — zero risk, no `/system` change.
2. If it passes your must‑haves, either keep the GSI or flash the **xun‑tuned** LineageOS / Project
   Mica QPR1 / AviumUI (A16+GApps).
3. For a Googlebook‑style desktop, build **LineageOS 24 + `vendor/pc/ui`**.
4. Only if you want the *proprietary* Googlebook image: extend `lse_emu` (run‑ahead), port quartz
   HALs to the xun vendor, and fight composer3/APEX — a long project.

## Open questions
- LineageOS 24 GSI: does Play Integrity/certification pass on xun? (test via DSU)
- AviumUI 16.2.0 for xun: verify build.prop (QPR level, security patch) before flashing.
- Windows/Linux: camera + sleep remain the gaps.