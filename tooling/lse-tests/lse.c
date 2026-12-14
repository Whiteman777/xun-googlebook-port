#include <stdint.h>
static uint64_t g;
int main(void){ __atomic_fetch_add(&g, 1ULL, __ATOMIC_ACQ_REL); return 0; }
