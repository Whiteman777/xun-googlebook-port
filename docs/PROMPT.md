# PROMPT — Port Android 17 Desktop ("Googlebook‑like") to the Redmi Pad SE (xun), or restore LineageOS

You are continuing an existing, heavily‑researched port. Read this fully before acting. Do **not** blind‑flash; the core problem has been that we cannot see boot logs, so establish logging first if you continue the port.

## Device
- **Xiaomi Redmi Pad SE 11"** — codename `xun`, SoC **SM6225 / Snapdragon 680**.
- CPU: **Cortex‑A73 + A53 = ARMv8.0‑A**. `/proc/cpuinfo`: `aes asimd crc32 sha1 sha2` — **NO `atomics` (LSE), NO `sve`**.
- 4 GB RAM, Adreno 610. Bootloader unlocked (orange state), A/B slots, fastboot works, `fastboot boot` only works with a v4 "shim" image (plain `fastboot boot` → "Bad Buffer Size").
- Firmware base: Xiaomi OS2.0.209 (Android 15), vendor API 35 (`ro.board.api_level=202404`).
- Serial for fastboot/adb: **<serial>**.

## Goal
Run Googlebook OS / an Android 17 desktop **natively** on xun (not DSU/GSI), or — if infeasible — restore LineageOS 22.2 so the tablet is usable.

## Critical conclusion already established (do not re‑litigate)
- **Googlebook "mica" is not viable on xun.** Its userspace is **ARMv8.1+/v8.3** (LSE + `LDAPR`) → SIGILL on A73/A53. Also: mica is **device‑specific** (Dell XPS Googlebook) and its framework **requires 232 Qualcomm laptop HALs** (composer3, allocator, `vendor.qti.*`, radio, SPU…) and waits forever for Googlebook vendor services (`vendor.google.desktop.vpd_executor`, GSC). Its UI (`SystemUITitan`, Pixel Launcher, `SettingsGoogle`) is **proprietary + platform‑key‑signed** (OpenBook proved it cannot be reused).
- **The realistic target is Google’s own AOSP Android 17 Desktop, arm64:** SDK package `system-images;android-37.1;android-desktop;arm64-v8a` ("Google APIs Desktop (Preview) ARM 64 v8a System Image", build `sdk_gdesktop_arm64-userdebug`, `CLE3.260929.007`, ~1.97 GB, sha1 `b8e59fe54758fcdb1d97f0910ec67b55484a8d47`). It is **Treble‑enabled**, **GSI‑layout** (`/system/product`, `/system/system_ext` symlinks), includes **GMS + Play**, `ro.build.characteristics=desktop`, `persist.wm.debug.force_desktop_first_on_default_display_for_testing=true`, overlays `SystemUIDesktopOverlay`/`SettingsDesktopOverlay`. It has sparse LSE (init 11, libc 15, linker 20, libbinder 13, libhwui 14, …).
- So: **A17 desktop system + xun’s stock A15 vendor + a 5.15.178 kernel that emulates LSE/LDAPR**.

## What has been built (all under `/home/whiteman/outputs/googlebook-xun/work/`)
- **LSE/LDAPR kernel emulator (working, complete)** — two implementations exist:
  - `kernel209/src/arch/arm64/kernel/lse_emu.c` (264 lines) + `arch/arm64/include/asm/lse_emu.h`, hooked into `do_el0_undef()` in `arch/arm64/kernel/traps.c` (`if (lse_emulate(regs, insn)) return;`). Handles LDADD/LDCLR/LDEOR/LDSET/LDSMAX/LDSMIN/LDUMAX/LDUMIN/SWP/CAS/**CASP**/**LDAPR**, all sizes. Uses `spin_lock_irqsave` + `get_user`/`put_user` (serialized, works).
  - `port/sm6225/kernel-618/common/arch/arm64/kernel/lse_emulate.c` — a `ldxr/stlxr` (LL/SC, futex‑style) version for 6.18, hooked into `do_el0_undef()`. Decode validated against 393 real LSE instructions from mica `init`.
- **Kernel that matches xun’s vendor modules:** `kernel209/src` is **5.15.178** and its built `arch/arm64/boot/Image` has vermagic **`5.15.178-android13-8-00021-g6f2f96be86b9-ab13729987`** (same as xun stock) **with `lse_emulate`**. This is what loads the stock `vendor_dlkm`/`system_dlkm` (A15).
- **Flashable package (`a17build/`):**
  - `boot-a17emu.img` — xun stock boot repacked (magiskboot) with the 5.15.178+emulator Image.
  - `super-a17.img` — super with `system_a`=A17 desktop system, `system_ext_a`/`product_a`=A17 desktop, `vendor_a`=**xun’s A15 vendor** with edits, `vendor_dlkm_a`/`system_dlkm_a`/`odm_a`=Lineage/xun.
  - `vbmeta_system-a17.img` — verification‑disabled (flags 3) so init mounts the ext4 system without dm‑verity.
  - `flash.sh`, `restore-lineage.sh`.
  - `vendor-fix.img` — xun vendor with: `/vendor/bin/boringssl_self_test{64,32}` replaced by tiny **exit‑0 stubs**, and `interface aidl …` lines added to health/light/power HAL rcs.
  - `system-pristine.img` — A17 desktop system with `boringssl_self_test{64,32}` stubbed and all `exec_start boringssl_self_test*` disabled in `init.boringssl.*.rc` (pristine `init.rc`, no edits).
- **A17 image extraction:** `a17d/` (`arm64-v8a/system.img` = GPT with `vbmeta`+`super`; `super.img`; `parts/{system,system_ext,product,vendor}.img` = ext4 from `lpunpack`; `build.prop`).

## Current failure
- The tablet is **bricked/bootlooping** on the A17 desktop build (falls back to fastboot). **It is currently in fastboot/recovery.**
- The **reboot reason** in `/metadata/bootstat/persist.sys.boot.reason` keeps reading **`reboot,boringssl-self-check-failed`** even after stubbing/disabling the self‑tests — it may be **stale**, or init fails before it is rewritten.
- **No reliable log has ever been captured**: no UART; ABL wipes pstore/ramoops; the `minidump` partition held a kernel log only for the earlier (5.15, mica) `el0_undef` panic; `on init` bootlog rc did not run; appending a bootlog to `init.rc` may itself break init.
- **Earlier confirmed evidence (from minidump on the 5.15 stock + mica test):** `el0_undef` → `Kernel panic - Attempted to kill init! exitcode=0x4` = **SIGILL** at init (the LSE issue). That is why the LSE emulator was written.

## The real blocker (searched, cross‑referenced)
The consistent bootloop across A17‑on‑old‑vendor is the **"new system on old vendor/kernel" compat gap**, *not* Xiaomi‑specific. LineageOS (A15) boots because it matches the vendor. Concrete causes + known fixes:
1. **BoringSSL self‑test** (`boringssl-self-check-failed`): BoringSSL **CRNGT** (continuous RNG test) rejects early‑boot entropy (`getrandom` constant before CRNG is seeded; xun has no HW RNG). Verified the A17 libs contain **no `RNDR`/`RNDRRS`** (so not an ISA RNG gap). Fix: stub the self‑test (done) or seed CRNG earlier. Waydroid #2499 has the same class on x86 (`RDRAND`).
2. **HAL lazy‑start / `waitForDeclaredService` hang**: vendor HAL rcs had **no `interface` line**, so Android 17’s `system_server` (health/lights/power) waits forever → bootloop. Fix (droidloom #67/#44): add `interface aidl android.hardware.<hal>.<Iface>/default` to the rc. **Applied** to xun health/light/power in `vendor-fix.img`.
3. **`waitForService` → `checkService`** for absent HALs (`services.jar` dex patch) and **neutralize frozen vendor‑HAL calls** (`libinputflingerEx` `saupwkProcessKey` → 75 s InputReader freeze → Watchdog soft‑reboot), and neutralize a custom SurfaceFlinger HWC command. (MysticGSI/mysticgsi `tools/porting/`.)
4. **`netbpfload-missing`**: A17 `bpfloader` is `/system/bin/false` stub with `reboot_on_failure=netbpfload-missing`. If **apexd can’t mount the tethering APEX** (`/data` unusable or `PRODUCT_COMPRESSED_APEX=true`), netbpfload never appears → reboot. (Taku‑OS #164.) Fix: uncompressed APEX, usable `/data`, or patch netbpfload.
5. **A17 `netbpfload` strictness** (droidloom 0001): aborts if it sees existing BPF programs or the file is on a different device. Fixes: `ro.bpf.kver_override=5.10.239` + t870 custom `netbpfload.rc` + `libbpf_android.so` string patch.
6. **Kernel version spoof** (`007-v` `uname` 5.15 shim; `gaokun3-dev`), so A17’s BPF/netd accept an older‑reported kernel.
7. **A16 works, A17 does not** on legacy Qualcomm kernels (RestlessOS #134/#182/#185) — same class.

## Reference repos (working implementations — build on these, don’t from scratch)
- `MysticGSI/mysticgsi` — A17 (OxygenOS 17) **verified booting on Xiaomi Mi A3 (SM6125, kernel 4.14.357)**; `tools/porting/` has the binary/framework patches (permissive‑init hexpatch, HWC, `libinputflingerEx`, `services.jar` `waitForService→checkService`).
- `denialwm/droidloom` — runs Android 17 on Linux; `android/aosp-patches/` = 44 A17 boot patches (`0001-netbpfload…`, `0044-health-…-declare-interface`, audio, keymint, minigbm, …); issues #67.
- `KadirJeager/googlebook-os-t870` — mica on LineageOS vendor; `apply_patches.py` + `yamalar/` (mica_servisleri VPD, health, orientation, SELinux, binder) + `mica-indir.py` (downloads mica from `https://dl.google.com/dl/edgedl/device/recovery/production_recovery.json`; devices: lapis/mica/moonstone/quartz/ruby — **all Snapdragon X Elite**).
- `danbyumagic/AluminumDSU` — Googlebook as DSU/GSI; AVB hashtree footer, VNDK, legacy HIDL, overlay removal.
- `Mhsbrian/OpenBook` — AOSP 17 desktop for x86; `device/anybook/common/desktop` = reusable desktop config/overlays; `docs/googlebook-ui.md` (why Titan UI can’t be reused).
- `mateusseiboth/android_vendor_pc_ui` (branch `lineage-24.0`) — Googlebook‑like desktop overlays for LineageOS 24.
- `eyzner/LineageOS-GSI` (Lineage 24 / A17 ARM64 GSI, EXT4+EROFS) and `manvindar/tb-x606v-android17` (A17 GSI on Cortex‑A53/v8.0) — proof A17 runs natively on v8.0 **if built without LSE**.

## Hardware/toolchain facts
- AOSP clang: `port/sm6225/kernel-618/prebuilts/clang-repo/clang-r584948c/bin/clang` (clang 22). Stock 5.15.178 was built with clang 14.0.7; genksyms CRCs are compiler‑independent so modules still load if vermagic matches.
- Tools: `mkfs.erofs` 1.9.4 (no `--file-contexts`), Android‑patched `mkfs.erofs` 1.8.3 at `port/sm6225/kernel-618/prebuilts/kbt/linux_musl-x86/bin/mkfs.erofs` (has `--file-contexts`/`--fs-config-file`), `lpmake/lpdump/lpunpack`, `simg2img`, `avbtool` 1.4.0, `magiskboot` at `/tmp/opencode/ak3n2/tools/magiskboot`, `e2fsck`/`debugfs`.
- ext4 images can be edited in place with `debugfs -w` (rm + write + `set_inode_field … mode 0100755`). System/vendor are ext4; super is sparse.
- Super: device size `6979321856`, group `qti_dynamic_partitions_a`, `--virtual-ab`. AVB testkey: `testkey_rsa2048.pem`; salt `c52bcdacda1f11787588ed65621db3415aa237008f04b11693d4b71a135ea90f`.

## Flash / restore commands
- Restore Lineage (makes it usable): `bash a17build/restore-lineage.sh <serial>` — flashes `lineage-xun/out/{boot,init_boot? in out2,vendor_boot,dtbo? in out2,vbmeta,vbmeta_system}.img` + `super-lineage.img`, `set_active a`.
- Flash A17 test: `bash a17build/flash.sh <serial>` (boot_a + vbmeta_system_a + super-a17), `set_active a`, reboot.
- Read reboot reason: boot `recovery-noadbauth.img` to `recovery_a`, `fastboot reboot recovery`, then `adb shell 'mount -t f2fs -o ro /dev/block/by-name/metadata /mnt; cat /mnt/bootstat/persist.sys.boot.reason'`.

## Immediate recommendations for the next agent
1. **Do not blind‑flash again.** First make a log: from a **bootable LineageOS base**, enable `logcat`/`dmesg` persistence to `/metadata` via a **small shell script** (not rc inline args, which broke init), or boot with a kernel that has a working `pstore`/`ramoops` at a non‑ABL address.
2. Then apply the patch list **one at a time**, checking the reboot reason each boot: CRNGT/self‑test → HAL `interface` lines (more than health/light/power: audio, sensors, gnss, vibrator, drm, keymint, gatekeeper…) → `waitForService→checkService` → `libinputflinger`/HWC → `netbpfload`/`ro.bpf.kver_override`/tethering APEX → kernel‑version spoof.
3. If convergence is not reached quickly, **restore LineageOS** and offer the **LineageOS A16/A17 + desktop‑UI** path (native, boots) instead of the A17 device image. Realistically, the A17 Googlebook desktop on SM6225 is a multi‑month compat project and may never be fully usable.
4. The tablet is **currently bricked (fastboot/looping)** — restoring is the safe default.

## Hard constraints / do‑nots
- Do not claim Googlebook/mica can run on ARMv8.0 without LSE emulation — proven false (init SIGILL).
- Do not reuse Google’s Titan/SystemUIGoogle UI — proprietary, platform‑signed.
- `ro.product.cpu.abilist` must stay `arm64-v8a` (LSE‑free) for native GSI/Lineage builds; the A17 desktop image is emulator‑target (sparse LSE) so it needs the kernel emulator.
- `/tmp` is a small tmpfs (≈7.8 GB); put big images on `/home`.