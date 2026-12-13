// SPDX-License-Identifier: GPL-2.0
/*
 * ARMv8.1 LSE atomic emulation for ARMv8.0 CPUs (Cortex-A73/A53, e.g. SD680).
 *
 * Googlebook (Quartz/mica) userspace is built with LSE atomics, which are
 * UNDEFINED instructions on this CPU. This is called from do_el0_undef() to
 * decode and emulate them so userspace survives. Decode logic adapted from
 * SildurFX/LSE-Emu (GPL-3.0-or-later); this file is GPL-2.0 for the kernel.
 *
 * Built in (not a module): the static /init hits LSE before modules load.
 */
#include <linux/types.h>
#include <linux/kernel.h>
#include <linux/spinlock.h>
#include <linux/uaccess.h>
#include <asm/ptrace.h>
#include <asm/lse_emu.h>

#define LSE_LD_MASK	0x3f200c00u
#define LSE_LD_VAL	0x38200000u
#define LSE_CAS_MASK	0x3fa07c00u
#define LSE_CAS_VAL	0x08a07c00u
#define LSE_CASP_MASK	0xbfa07c00u
#define LSE_CASP_VAL	0x08207c00u

static DEFINE_SPINLOCK(lse_lock);

#define RD(regs, r)	((r) == 31 ? 0UL : (regs)->regs[(r)])
#define WR(regs, r, v)	do { if ((r) != 31) (regs)->regs[(r)] = (v); } while (0)

static u64 lse_mask_size(u64 v, unsigned size)
{
	switch (size) {
	case 0: return (u8)v;
	case 1: return (u16)v;
	case 2: return (u32)v;
	default: return v;
	}
}

static int lse_load(void __user *p, unsigned size, u64 *v)
{
	switch (size) {
	case 0: { u8  t; if (get_user(t, (u8  __user *)p)) return -EFAULT; *v = t; return 0; }
	case 1: { u16 t; if (get_user(t, (u16 __user *)p)) return -EFAULT; *v = t; return 0; }
	case 2: { u32 t; if (get_user(t, (u32 __user *)p)) return -EFAULT; *v = t; return 0; }
	default:{ u64 t; if (get_user(t, (u64 __user *)p)) return -EFAULT; *v = t; return 0; }
	}
}

static int lse_store(void __user *p, unsigned size, u64 v)
{
	switch (size) {
	case 0: return put_user((u8)v,  (u8  __user *)p);
	case 1: return put_user((u16)v, (u16 __user *)p);
	case 2: return put_user((u32)v, (u32 __user *)p);
	default:return put_user(v, (u64 __user *)p);
	}
}

static u64 lse_smax(u64 a, u64 b, unsigned size)
{
	switch (size) {
	case 0: return (u8)max((s8)a, (s8)b);
	case 1: return (u16)max((s16)a, (s16)b);
	case 2: return (u32)max((s32)a, (s32)b);
	default:return (u64)max((s64)a, (s64)b);
	}
}

static u64 lse_smin(u64 a, u64 b, unsigned size)
{
	switch (size) {
	case 0: return (u8)min((s8)a, (s8)b);
	case 1: return (u16)min((s16)a, (s16)b);
	case 2: return (u32)min((s32)a, (s32)b);
	default:return (u64)min((s64)a, (s64)b);
	}
}

static u64 lse_umax(u64 a, u64 b, unsigned size)
{
	a = lse_mask_size(a, size);
	b = lse_mask_size(b, size);
	return a > b ? a : b;
}

static u64 lse_umin(u64 a, u64 b, unsigned size)
{
	a = lse_mask_size(a, size);
	b = lse_mask_size(b, size);
	return a < b ? a : b;
}

/*
 * op: 0 add, 1 clr, 2 eor, 3 set, 4 smax, 5 smin, 6 umax, 7 umin, 8 swp
 * Returns the old value; *err set on fault/unsupported.
 */
static u64 lse_rmw(void __user *p, unsigned size, unsigned op, u64 v, int *err)
{
	unsigned long flags;
	u64 old = 0, nw = 0;

	spin_lock_irqsave(&lse_lock, flags);
	if (lse_load(p, size, &old)) {
		*err = -EFAULT;
		goto out;
	}
	v = lse_mask_size(v, size);
	switch (op) {
	case 0: nw = old + v; break;
	case 1: nw = old & ~v; break;
	case 2: nw = old ^ v; break;
	case 3: nw = old | v; break;
	case 4: nw = lse_smax(old, v, size); break;
	case 5: nw = lse_smin(old, v, size); break;
	case 6: nw = lse_umax(old, v, size); break;
	case 7: nw = lse_umin(old, v, size); break;
	case 8: nw = v; break;
	default:
		*err = -EINVAL;
		goto out;
	}
	if (lse_store(p, size, nw))
		*err = -EFAULT;
out:
	spin_unlock_irqrestore(&lse_lock, flags);
	return old;
}

static int lse_cas(void __user *p, unsigned size, u64 exp, u64 des, u64 *old)
{
	unsigned long flags;
	int err = 0;

	exp = lse_mask_size(exp, size);
	des = lse_mask_size(des, size);

	spin_lock_irqsave(&lse_lock, flags);
	if (lse_load(p, size, old)) {
		err = -EFAULT;
		goto out;
	}
	if (lse_mask_size(*old, size) == exp) {
		if (lse_store(p, size, des))
			err = -EFAULT;
	}
out:
	spin_unlock_irqrestore(&lse_lock, flags);
	return err;
}

static int lse_casp(void __user *p, unsigned size, struct pt_regs *regs,
		    unsigned rs, unsigned rt)
{
	unsigned long flags;
	u64 e0 = RD(regs, rs), e1 = RD(regs, rs + 1);
	u64 d0 = RD(regs, rt), d1 = RD(regs, rt + 1);
	int err = 0;

	spin_lock_irqsave(&lse_lock, flags);
	if (size == 0) {
		u32 a, b;
		u64 oldpair, exppair = (u32)e0 | ((u64)(u32)e1 << 32);
		u64 despair = (u32)d0 | ((u64)(u32)d1 << 32);

		if (get_user(a, (u32 __user *)p) ||
		    get_user(b, (u32 __user *)((char __user *)p + 4))) {
			err = -EFAULT;
			goto out;
		}
		oldpair = (u64)a | ((u64)b << 32);
		if (oldpair == exppair) {
			if (put_user((u32)despair, (u32 __user *)p) ||
			    put_user((u32)(despair >> 32),
				     (u32 __user *)((char __user *)p + 4)))
				err = -EFAULT;
		}
		WR(regs, rs, (u32)oldpair);
		WR(regs, rs + 1, oldpair >> 32);
	} else {
		u64 o0 = 0, o1 = 0;

		if (get_user(o0, (u64 __user *)p) ||
		    get_user(o1, (u64 __user *)((char __user *)p + 8))) {
			err = -EFAULT;
			goto out;
		}
		if (o0 == e0 && o1 == e1) {
			if (put_user(d0, (u64 __user *)p) ||
			    put_user(d1, (u64 __user *)((char __user *)p + 8)))
				err = -EFAULT;
		}
		WR(regs, rs, o0);
		WR(regs, rs + 1, o1);
	}
out:
	spin_unlock_irqrestore(&lse_lock, flags);
	return err;
}

bool lse_emulate(struct pt_regs *regs, u32 insn)
{
	u32 i = insn;
	unsigned rt = i & 31, rn = (i >> 5) & 31, rs = (i >> 16) & 31;
	unsigned size = i >> 30;
	void __user *p;

	if (compat_user_mode(regs))
		return false;

	p = (void __user *)(rn == 31 ? regs->sp : regs->regs[rn]);

	/* LD<op>, SWP, LDAPR */
	if ((i & LSE_LD_MASK) == LSE_LD_VAL) {
		unsigned o3 = (i >> 15) & 1, opc = (i >> 12) & 7, op;
		u64 old, v;
		int err = 0;

		if (!o3) {
			op = opc;
		} else if (opc == 0) {			/* SWP */
			op = 8;
		} else if (opc == 4 && rs == 31 &&
			   (i & (1u << 23)) && !(i & (1u << 22))) {	/* LDAPR */
			if (lse_load(p, size, &v))
				return false;
			WR(regs, rt, v);
			regs->pc += 4;
			return true;
		} else {
			return false;
		}

		old = lse_rmw(p, size, op, RD(regs, rs), &err);
		if (err)
			return false;
		WR(regs, rt, old);
		regs->pc += 4;
		return true;
	}

	/* CAS */
	if ((i & LSE_CAS_MASK) == LSE_CAS_VAL) {
		u64 old = 0;

		if (lse_cas(p, size, RD(regs, rs), RD(regs, rt), &old))
			return false;
		WR(regs, rs, old);
		regs->pc += 4;
		return true;
	}

	/* CASP */
	if ((i & LSE_CASP_MASK) == LSE_CASP_VAL) {
		if ((rs & 1) || (rt & 1))
			return false;
		if (lse_casp(p, size, regs, rs, rt))
			return false;
		regs->pc += 4;
		return true;
	}

	return false;
}