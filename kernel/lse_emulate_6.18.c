// SPDX-License-Identifier: GPL-2.0
/*
 * ARMv8.1 LSE / ARMv8.3 LDAPR emulation for ARMv8.0 CPUs (EL0 only).
 *
 * Some userspace is built assuming FEAT_LSE (LDADD/LDCLR/LDEOR/LDSET,
 * LDSMAX/LDSMIN/LDUMAX/LDUMIN, SWP, CAS) and FEAT_LRCPC (LDAPR).  On CPUs
 * without those extensions these raise an EL0 undefined-instruction trap.
 * Emulate them with ARMv8.0 load/store-exclusive so the binaries run.
 *
 * User accesses use ldxr/stlxr with extable fixups (as in
 * arch/arm64/include/asm/futex.h); PAN is enabled by the caller for the
 * whole load/compute/store sequence.
 */
#include <linux/uaccess.h>
#include <linux/atomic.h>
#include <linux/kernel.h>
#include <linux/types.h>
#include <asm/ptrace.h>
#include <asm/barrier.h>
#include <asm/errno.h>

/* called from do_el0_undef() in traps.c */
bool try_emulate_lse(struct pt_regs *regs, u32 insn);

#define LSE_MAX_LOOPS 128
#define LSE_ENABLE()  uaccess_enable_privileged()
#define LSE_DISABLE() uaccess_disable_privileged()

/* caller must have PAN enabled.  returns 0 and *v=old, or -EFAULT */
#define DEF_LDX(sfx, type, ldxinsn)					\
static inline int lse_ldx_##sfx(void __user *p, u64 *v)			\
{									\
	int err; u32 tmp;						\
	asm volatile(							\
"1:	" ldxinsn "	%w0, %2\n"					\
"	mov	%w1, #0\n"						\
"2:\n"									\
	_ASM_EXTABLE_UACCESS_ERR(1b, 2b, %w1)				\
	: "=&r"(tmp), "=&r"(err), "+Q"(*(type __user *)p)		\
	:								\
	: "memory");							\
	*v = tmp;							\
	return err;							\
}
DEF_LDX(8,  u8,  "ldxrb")
DEF_LDX(16, u16, "ldxrh")
DEF_LDX(32, u32, "ldxr")
#undef DEF_LDX

static inline int lse_ldx_64(void __user *p, u64 *v)
{
	int err; u64 tmp;
	asm volatile(
"1:	ldxr	%0, %2\n"
"	mov	%w1, #0\n"
"2:\n"
	_ASM_EXTABLE_UACCESS_ERR(1b, 2b, %w1)
	: "=&r"(tmp), "=&r"(err), "+Q"(*(u64 __user *)p)
	:
	: "memory");
	*v = tmp;
	return err;
}

/* caller must have PAN enabled.  returns 0 stored, 1 retry, -EFAULT */
#define DEF_STX(sfx, type, stxinsn, w)					\
static inline int lse_stx_##sfx(void __user *p, u64 v)			\
{									\
	int err, st; type tmp = (type)v;				\
	asm volatile(							\
"1:	" stxinsn "	%w1, " w "3, %2\n"				\
"	mov	%w0, #0\n"						\
"2:\n"									\
	_ASM_EXTABLE_UACCESS_ERR(1b, 2b, %w0)				\
	: "=&r"(err), "=&r"(st), "+Q"(*(type __user *)p), "=&r"(tmp)	\
	:								\
	: "memory");							\
	return err < 0 ? err : st;					\
}
DEF_STX(8,  u8,  "stlxrb", "%w")
DEF_STX(16, u16, "stlxrh", "%w")
DEF_STX(32, u32, "stlxr",  "%w")
#undef DEF_STX

static inline int lse_stx_64(void __user *p, u64 v)
{
	int err, st; u64 tmp = v;
	asm volatile(
"1:	stlxr	%w1, %3, %2\n"
"	mov	%w0, #0\n"
"2:\n"
	_ASM_EXTABLE_UACCESS_ERR(1b, 2b, %w0)
	: "=&r"(err), "=&r"(st), "+Q"(*(u64 __user *)p), "=&r"(tmp)
	:
	: "memory");
	return err < 0 ? err : st;
}

static inline int lse_ldx(void __user *p, unsigned size, u64 *v)
{
	switch (size) {
	case 0: return lse_ldx_8(p, v);
	case 1: return lse_ldx_16(p, v);
	case 2: return lse_ldx_32(p, v);
	default: return lse_ldx_64(p, v);
	}
}
static inline int lse_stx(void __user *p, unsigned size, u64 v)
{
	switch (size) {
	case 0: return lse_stx_8(p, v);
	case 1: return lse_stx_16(p, v);
	case 2: return lse_stx_32(p, v);
	default: return lse_stx_64(p, v);
	}
}

static inline u64 lse_mask(unsigned size)
{
	return size == 3 ? ~0ULL : ((1ULL << (8u << size)) - 1);
}

/* op: 0 add, 1 clr, 2 eor, 3 set, 4 smax, 5 smin, 6 umax, 7 umin */
static u64 lse_apply(unsigned op, unsigned size, u64 old, u64 v)
{
	u64 m = lse_mask(size);
	u64 o = old & m, nv = v & m;
	unsigned sh = 64 - (8u << size);

	switch (op) {
	case 0: return (o + nv) & m;
	case 1: return o & ~nv;
	case 2: return o ^ nv;
	case 3: return o | nv;
	case 4: return ((s64)(o << sh) >> sh) > ((s64)(nv << sh) >> sh) ? o : nv;
	case 5: return ((s64)(o << sh) >> sh) < ((s64)(nv << sh) >> sh) ? o : nv;
	case 6: return o > nv ? o : nv;
	default: return o < nv ? o : nv;
	}
}

static int lse_rmw(void __user *p, unsigned size, unsigned op, u64 v, u64 *old)
{
	int i, r = -EAGAIN;
	u64 o;

	LSE_ENABLE();
	for (i = 0; i < LSE_MAX_LOOPS; i++) {
		r = lse_ldx(p, size, &o);
		if (r)
			break;
		r = lse_stx(p, size, lse_apply(op, size, o, v));
		if (r <= 0)
			break;
	}
	LSE_DISABLE();
	if (r == 0)
		*old = o;
	return r;
}

static int lse_swap(void __user *p, unsigned size, u64 v, u64 *old)
{
	int i, r = -EAGAIN;
	u64 o;

	LSE_ENABLE();
	for (i = 0; i < LSE_MAX_LOOPS; i++) {
		r = lse_ldx(p, size, &o);
		if (r)
			break;
		r = lse_stx(p, size, v);
		if (r <= 0)
			break;
	}
	LSE_DISABLE();
	if (r == 0)
		*old = o;
	return r;
}

static int lse_cas(void __user *p, unsigned size, u64 exp, u64 neu, u64 *old)
{
	int i, r = -EAGAIN;
	u64 o, m = lse_mask(size);

	LSE_ENABLE();
	for (i = 0; i < LSE_MAX_LOOPS; i++) {
		r = lse_ldx(p, size, &o);
		if (r)
			break;
		if ((o & m) != (exp & m)) {
			r = 0;		/* not equal: success, returns old */
			break;
		}
		r = lse_stx(p, size, neu);
		if (r <= 0)
			break;
	}
	LSE_DISABLE();
	if (r == 0)
		*old = o;
	return r;
}

static int lse_ldapr(void __user *p, unsigned size, u64 *v)
{
	u64 tmp = 0;
	int r;

	switch (size) {
	case 0: { u8  x; r = get_user(x, (u8  __user *)p); tmp = x; break; }
	case 1: { u16 x; r = get_user(x, (u16 __user *)p); tmp = x; break; }
	case 2: { u32 x; r = get_user(x, (u32 __user *)p); tmp = x; break; }
	default: { u64 x; r = get_user(x, (u64 __user *)p); tmp = x; break; }
	}
	if (!r) {
		smp_rmb();
		*v = tmp;
	}
	return r;
}

/*
 * Decode one LSE/LDAPR instruction.  Returns true if it was ours and has been
 * emulated (registers + pc updated), false otherwise (fall through to SIGILL).
 */
bool try_emulate_lse(struct pt_regs *regs, u32 i)
{
	unsigned rt = i & 31, rn = (i >> 5) & 31, rs = (i >> 16) & 31;
	unsigned size = i >> 30, o3 = (i >> 15) & 1, opc = (i >> 12) & 7, op;
	void __user *p = (void __user *)(rn == 31 ? regs->sp : regs->regs[rn]);
	u64 old = 0, v;
	int r;

#define LSE_RD(r) ((r) >= 31 ? 0 : regs->regs[(r)])
#define LSE_WR(r, val) do { if ((r) < 31) regs->regs[(r)] = (val); } while (0)

	/* LD<op> / SWP / LDAPR */
	if ((i & 0x3f200c00) == 0x38200000) {
		if (!o3) {
			op = opc;			/* LDADD..LDUMIN */
		} else if (opc == 0) {
			r = lse_swap(p, size, LSE_RD(rs), &old);
			if (r)
				return false;
			LSE_WR(rt, old);
			goto done;
		} else if (opc == 4 && rs == 31 &&
			   (i & (1u << 23)) && !(i & (1u << 22))) {
			r = lse_ldapr(p, size, &v);
			if (r)
				return false;
			LSE_WR(rt, v);
			goto done;
		} else {
			return false;
		}
		r = lse_rmw(p, size, op, LSE_RD(rs), &old);
		if (r)
			return false;
		LSE_WR(rt, old);
		goto done;
	}

	/* CAS */
	if ((i & 0x3fa07c00) == 0x08a07c00) {
		r = lse_cas(p, size, LSE_RD(rs), LSE_RD(rt), &old);
		if (r)
			return false;
		LSE_WR(rs, old);
		goto done;
	}

	/* CASP (128-bit pair) not emulated yet */
	if ((i & 0xbfa07c00) == 0x08207c00)
		return false;

	return false;

done:
	regs->pc += 4;
	return true;
#undef LSE_RD
#undef LSE_WR
}