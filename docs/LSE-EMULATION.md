# LSE emulation design (kernel trap) and alternatives

## Implementations in this repo
- `kernel/lse_emu.c` + `lse_emu.h` — **5.15.178** trap emulator, hooked from `do_el0_undef()`
  (`if (lse_emulate(regs, insn)) return;`). Decodes LDADD/LDCLR/LDEOR/LDSET/LDSMAX/LDSMIN/LDUMAX/
  LDUMIN/SWP/CAS/CASP + LDAPR (all sizes). Uses spinlock + `get_user`/`put_user` (serialized).
- `kernel/lse_emulate_6.18.c` — LL/SC (`ldxr`/`stlxr`) variant for a 6.18 kernel.
- Verified against 393 real LSE instructions decoded from mica `init`.

## Performance problem
`libhwui.so` has ~10,734 unguarded LSE sites. Each executed one traps to the kernel. The exact
cost depends on how many are hot (Skia atomics for refcounts vs hot loops). The kernel emulator is
**correct by construction**; it may be slow.

## Improvement: basic‑block run‑ahead (from `NORD-LABS/gbos-tremont`)
The x86 Tremont port's `isa_emu_tremont.c` decodes **up to 64 consecutive trapping ops per single
`#UD`** entry (non‑faulting user copies), instead of one trap per instruction. Same idea applies to
LSE: on a trap, decode ahead and emulate a run of LSE ops, returning once. Also useful:
- ratelimited logging of unhandled traps with VMA + hex bytes (boot debugging),
- per‑task state if register state must be split.

## Static rewriter (AOT ELF patch) — why we did NOT do it
Replace LSE with LL/SC trampolines before flashing. Conceptually valid (LL/SC is how outline
atomics work) but unsafe as a naive sweep:
- **Register clobber:** the canonical sequences (LLVM compiler‑rt `aarch64/lse.S`) clobber
  **x15/x16/x17 + NZCV**; arbitrary inline code may use them as operands/base — needs liveness analysis.
- **NZCV:** LSE doesn't set flags; a trampoline's `cmp/cbnz` does → must save/restore.
- **Data in `.text`:** linear sweep decodes jump tables as LSE and corrupts them (gbos-duet hit this).
- **APEX:** `libc`/`linker` are in `com.android.runtime.apex`; need re‑signing apexd trusts.
- **ELF:** adding a `PT_LOAD`/phdr can break Bionic's loader layout.
→ binary‑recompiler‑grade effort, high risk.

## Safer alternatives
1. Swap only the hot libs (`libhwui`, `libc`, `linker`) for the emulator image's **guarded** builds.
2. Userspace `SIGILL` handler that emulates LSE in‑process (no binary edits, no APEX).
3. Use the emulator image as the native layer (v8.0‑safe) — the `gbos-duet` hybrid approach.