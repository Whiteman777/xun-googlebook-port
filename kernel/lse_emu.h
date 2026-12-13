/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __ASM_LSE_EMU_H
#define __ASM_LSE_EMU_H

struct pt_regs;

bool lse_emulate(struct pt_regs *regs, u32 insn);

#endif /* __ASM_LSE_EMU_H */