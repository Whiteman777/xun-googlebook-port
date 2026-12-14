// LSE atomic emulation test for ARMv8.0 (built with -march=armv8.1-a+lse).
#include <stdio.h>
#include <stdint.h>

static int fails;
#define T(name, got, exp) do { \
	unsigned long long g = (got), e = (exp); \
	if (g != e) { printf("FAIL %s got=%llx exp=%llx\n", name, g, e); fails++; } \
	else printf("ok   %s\n", name); \
} while (0)

static inline uint32_t ldsmax32(uint32_t *p, uint32_t v)
{ uint32_t o; asm volatile("ldsmax %w0, %w1, [%2]" : "=r"(o) : "r"(v), "r"(p) : "memory"); return o; }
static inline uint32_t ldsmin32(uint32_t *p, uint32_t v)
{ uint32_t o; asm volatile("ldsmin %w0, %w1, [%2]" : "=r"(o) : "r"(v), "r"(p) : "memory"); return o; }
static inline uint32_t ldumax32(uint32_t *p, uint32_t v)
{ uint32_t o; asm volatile("ldumax %w0, %w1, [%2]" : "=r"(o) : "r"(v), "r"(p) : "memory"); return o; }
static inline uint32_t ldumin32(uint32_t *p, uint32_t v)
{ uint32_t o; asm volatile("ldumin %w0, %w1, [%2]" : "=r"(o) : "r"(v), "r"(p) : "memory"); return o; }
static inline uint32_t ldapr32(const uint32_t *p)
{ uint32_t v; asm volatile("ldapr %w0, [%1]" : "=r"(v) : "r"(p) : "memory"); return v; }

int main(void)
{
	uint32_t a = 10, b = 0xF0, c = 0x0F, d = 0xAA, e = 0x12345678;
	uint64_t q = 100, q2 = 0xFF00FF00FF00FF00ULL;

	T("ldadd32.ret", __atomic_fetch_add(&a, 5, __ATOMIC_ACQ_REL), 10);
	T("ldadd32.val", a, 15);
	T("ldclr32.ret", __atomic_fetch_and(&b, 0x0F, __ATOMIC_ACQ_REL), 0xF0);
	T("ldclr32.val", b, 0x00);
	T("ldeor32.ret", __atomic_fetch_xor(&c, 0xFF, __ATOMIC_ACQ_REL), 0x0F);
	T("ldeor32.val", c, 0xF0);
	T("ldset32.ret", __atomic_fetch_or(&d, 0x55, __ATOMIC_ACQ_REL), 0xAA);
	T("ldset32.val", d, 0xFF);
	T("swp32.ret", __atomic_exchange_n(&e, 0xDEADBEEF, __ATOMIC_ACQ_REL), 0x12345678);
	T("swp32.val", e, 0xDEADBEEF);
	T("ldadd64.ret", __atomic_fetch_add(&q, 23, __ATOMIC_ACQ_REL), 100);
	T("ldadd64.val", q, 123);
	T("swp64.ret", __atomic_exchange_n(&q2, 0x1122334455667788ULL, __ATOMIC_ACQ_REL), 0xFF00FF00FF00FF00ULL);
	T("swp64.val", q2, 0x1122334455667788ULL);

	uint32_t mx = 5;
	T("ldsmax32.ret", ldsmax32(&mx, 0xFFFFFFFFu), 5);       /* signed max(5, -1) = 5 */
	T("ldsmax32.val", mx, 5);
	uint32_t mx2 = 5;
	T("ldsmax32b.ret", ldsmax32(&mx2, 7), 5);               /* signed max(5, 7) = 7 */
	T("ldsmax32b.val", mx2, 7);
	uint32_t mx3 = 5;
	T("ldsmax32c.ret", ldsmax32(&mx3, 3), 5);               /* signed max(5, 3) = 5 */
	T("ldsmax32c.val", mx3, 5);
	uint32_t mn = 5;
	T("ldsmin32.ret", ldsmin32(&mn, 0xFFFFFFFFu), 5);       /* -1 < 5 */
	T("ldsmin32.val", mn, 0xFFFFFFFFu);
	uint32_t um = 5;
	T("ldumax32.ret", ldumax32(&um, 0xFFFFFFFFu), 5);
	T("ldumax32.val", um, 0xFFFFFFFFu);
	uint32_t un = 5;
	T("ldumin32.ret", ldumin32(&un, 0xFFFFFFFFu), 5);
	T("ldumin32.val", un, 5);

	uint32_t ld = 0xCAFEBABE;
	T("ldapr32", ldapr32(&ld), 0xCAFEBABE);

	uint32_t casv = 7;
	uint32_t expected = 7;
	T("cas32.ok", __atomic_compare_exchange_n(&casv, &expected, 9, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE), 1);
	T("cas32.val", casv, 9);
	uint32_t expected2 = 100, casv2 = 7;
	T("cas32.fail", __atomic_compare_exchange_n(&casv2, &expected2, 9, 0, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE), 0);
	T("cas32.fail_old", expected2, 7);
	T("cas32.fail_val", casv2, 7);

	printf(fails ? "RESULT: FAIL (%d)\n" : "RESULT: PASS\n", fails);
	return fails ? 1 : 0;
}