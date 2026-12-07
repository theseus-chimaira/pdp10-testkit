/* Each marked interval is one explicitly stated volatile contract.
 * No library dependency; constants are checked outside the interval.
 */
volatile unsigned int watch_scalar[9];
volatile unsigned int watch_pair[13];
volatile unsigned int phase;
unsigned int fail_id;

#define RMW(name, expr) \
    static unsigned int name(volatile unsigned int *p, unsigned int a) \
        __attribute__((noinline)); \
    static unsigned int name(volatile unsigned int *p, unsigned int a) \
    { unsigned int b = *p; b = (expr); *p = b; return b; }

RMW(f_and, a & b)
RMW(f_andca, ~a & b)
RMW(f_andcm, a & ~b)
RMW(f_xor, a ^ b)
RMW(f_ior, a | b)
RMW(f_nor, ~(a | b))
RMW(f_eqv, ~(a ^ b))
RMW(f_setcm, ~b)
RMW(f_orca, ~a | b)
RMW(f_orcm, a | ~b)
RMW(f_nand, ~(a & b))

static unsigned int store_not(volatile unsigned int *p, unsigned int a)
    __attribute__((noinline));
static unsigned int store_not(volatile unsigned int *p, unsigned int a)
{
    a = ~a;
    *p = a;
    return a;
}

static unsigned int reread(volatile unsigned int *p, unsigned int a)
    __attribute__((noinline));
static unsigned int reread(volatile unsigned int *p, unsigned int a)
{
    *p ^= a;
    return *p;
}

static unsigned int read_twice(volatile unsigned int *p)
    __attribute__((noinline));
static unsigned int read_twice(volatile unsigned int *p)
{
    unsigned int a = *p;
    unsigned int b = *p;
    return a ^ b;
}

#define CHECK(call, expected) do { \
    ++fail_id; watch_scalar[3] = b; phase = 1; \
    result = (call); phase = 0; \
    if (result != (expected) || watch_scalar[3] != (expected)) return 1; \
    if (watch_scalar[2] != 0123456701234U || \
        watch_scalar[4] != 0765432107654U) return 1; \
} while (0)

int main(void)
{
    unsigned int a = 0525252525252U;
    unsigned int b = 0333333333333U;
    unsigned int result;
    volatile unsigned int *p = &watch_scalar[3];

    watch_scalar[2] = 0123456701234U;
    watch_scalar[4] = 0765432107654U;
    CHECK(f_and(p, a), a & b);
    CHECK(f_andca(p, a), ~a & b);
    CHECK(f_andcm(p, a), a & ~b);
    CHECK(f_xor(p, a), a ^ b);
    CHECK(f_ior(p, a), a | b);
    CHECK(f_nor(p, a), ~(a | b));
    CHECK(f_eqv(p, a), ~(a ^ b));
    CHECK(f_setcm(p, a), ~b);
    CHECK(f_orca(p, a), ~a | b);
    CHECK(f_orcm(p, a), a | ~b);
    CHECK(f_nand(p, a), ~(a & b));
    CHECK(store_not(p, a), ~a);
    CHECK(reread(p, a), a ^ b);
    ++fail_id;
    watch_scalar[3] = b;
    phase = 1;
    result = read_twice(p);
    phase = 0;
    if (result != 0 || watch_scalar[3] != b) return 1;
    fail_id = 0;
    return 0;
}
