/* Defined object accesses: first native9 slot on local and argument
 * frames, signed indices, every residual slot, call stack offsets.
 * Compute the expected local pointer independently from its word Y. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector_v1769;
volatile int endpoint_v1769;
struct frame_v1769 {
    unsigned head;
    unsigned char a[24];
    unsigned tail;
};
static unsigned long NI expected_v1769(unsigned long base, int n)
{
    int q = n / 4;
    int r = n % 4;
    if (r < 0) { r += 4; --q; }
    return ((unsigned long)(27 - 9 * r) << 30) | (9UL << 24)
        | ((base + (unsigned long)q) & 0777777UL);
}
static unsigned NI observe_v1769(volatile unsigned char *p,
    unsigned a, unsigned b, unsigned c, unsigned d, unsigned e,
    unsigned f, unsigned g, unsigned long raw)
{
    if ((unsigned long)p != raw || a+b+c+d+e+f+g != 28U)
        return 01000U;
    return *p;
}
static int NI local_v1769(int n)
{
    volatile struct frame_v1769 s;
    unsigned j;
    unsigned long raw;
    s.head = 0123456701234U; s.tail = 0765432107654U;
    for (j = 0; j < 24; ++j) s.a[j] = 0100U + j;
    raw = expected_v1769((unsigned long)&s.a[4], n);
    if (observe_v1769(&s.a[4]+n,1,2,3,4,5,6,7,raw)
        != 0104U+(unsigned)n) return 1;
    /* One-past formation through a runtime-loaded index, then back. */
    {
        volatile unsigned char *end;
        int e = endpoint_v1769;
        end = &s.a[4] + e;
        if ((unsigned long)end != expected_v1769((unsigned long)&s.a[4], 20)) return 1;
        if (end != s.a + 24 || *(end - 1) != 0127U) return 1;
    }
    s.a[4+n] = 0777U;
    for (j = 0; j < 24; ++j)
        if (s.a[j] != (j == (unsigned)(4+n) ? 0777U : 0100U+j)) return 1;
    return s.head != 0123456701234U || s.tail != 0765432107654U;
}
static int NI param_v1769(volatile struct frame_v1769 s, int n)
{
    unsigned j;
    unsigned long raw = expected_v1769((unsigned long)&s.a[4], n);
    if (observe_v1769(&s.a[4]+n,1,2,3,4,5,6,7,raw)
        != 0104U+(unsigned)n) return 1;
    /* One-past formation through a runtime-loaded index, then back. */
    {
        volatile unsigned char *end;
        int e = endpoint_v1769;
        end = &s.a[4] + e;
        if ((unsigned long)end != expected_v1769((unsigned long)&s.a[4], 20)) return 1;
        if (end != s.a + 24 || *(end - 1) != 0127U) return 1;
    }
    s.a[4+n] = 0777U;
    for (j = 0; j < 24; ++j)
        if (s.a[j] != (j == (unsigned)(4+n) ? 0777U : 0100U+j)) return 1;
    return s.head != 0123456701234U || s.tail != 0765432107654U;
}
int main(void)
{
    struct frame_v1769 s;
    int n;
    unsigned j;
    s.head = 0123456701234U; s.tail = 0765432107654U;
    for (j = 0; j < 24; ++j) s.a[j] = 0100U+j;
    endpoint_v1769 = 20;
    for (n = -4; n < 20; ++n) {
        selector_v1769 = (unsigned)n;
        fail_id = 1U+(unsigned)(n+4);
        if (local_v1769((int)selector_v1769)) return 1;
        fail_id = 25U+(unsigned)(n+4);
        if (param_v1769(s,(int)selector_v1769)) return 1;
        for (j = 0; j < 24; ++j) if (s.a[j] != 0100U+j) return 1;
    }
    fail_id = 0;
    return 0;
}
