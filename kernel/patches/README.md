# Kernel patch hooks for the LSE emulator

The emulators in `kernel/` are drop‑in source files; you must wire them into the trap handler.

## 5.15.178 (`kernel/lse_emu.c` + `lse_emu.h`)
1. Copy `lse_emu.c` → `arch/arm64/kernel/lse_emu.c`, `lse_emu.h` → `arch/arm64/include/asm/lse_emu.h`.
2. `arch/arm64/kernel/Makefile`: add `obj-y += lse_emu.o`.
3. `arch/arm64/kernel/traps.c`, in `do_el0_undef()` (or the EL0 undefined‑instruction handler),
   before the default `force_signal_inject(SIGILL, ...)`:

   ```c
   #include <asm/lse_emu.h>
   ...
   if (lse_emulate(regs, insn))   /* returns true if emulated, PC advanced */
       return;
   ```
4. Build with the matching vermagic so xun's vendor modules load
   (`5.15.178-android13-8-00021-g6f2f96be86b9-ab13729987`). Example:
   ```
   make ARCH=arm64 LLVM=1 LOCALVERSION=-android13-8-00021-g6f2f96be86b9-ab13729987 Image
   ```

## 6.18 (`kernel/lse_emulate_6.18.c`)
Same idea, LL/SC (`ldxr`/`stlxr`) implementation; hook in `do_el0_undef()`.

## Optional: DBG_REBOOT
`kernel/reboot.c` can `panic("DBG_REBOOT …")` on reboot so the bootloader captures a `minidump`
(the only readable log channel on xun). See `docs/DEBUG-logging.md`.

## Notes / limitations
- The emulator covers LSE (LDADD/LDCLR/LDEOR/LDSET/LDSMAX/LDSMIN/LDUMAX/LDUMIN/SWP/CAS/CASP,
  all sizes) and LDAPR. Quartz/mica do **not** use LDAPUR/STLUR/ST<op>/PAuth in the boot path.
- MTE/MOPS/dotprod are runtime‑dispatched by bionic (no HWCAP on A73/A53 → fallback), so no
  emulation needed.
- Not yet implemented: **run‑ahead** (see `LSE-EMULATION.md`) — a big win for libhwui's ~10k sites.