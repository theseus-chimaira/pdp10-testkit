/* CAI compares an accumulator to an unsigned 18-bit immediate.
 * When the immediate comes from a masked index, RTL can have the
 * operands in the opposite order. Exercise all six relations for
 * plain and displaced index operands, including modulo-18-bit wrap.
 * Independent expected masks use bit order LT, LE, EQ, NE, GE, GT. */
static volatile int selected;
volatile unsigned int fail_id;

#define NOINLINE __attribute__((noinline))
#define MASK 0777777UL
#define REL(name, lhs, op) \
    static NOINLINE int name(unsigned long x, int y) \
    { \
        if ((int)(lhs) op y) { selected = 1; return 1; } \
        selected = 0; return 0; \
    }
#define ALL(prefix, lhs) \
    REL(prefix##_lt, lhs, <) \
    REL(prefix##_le, lhs, <=) \
    REL(prefix##_eq, lhs, ==) \
    REL(prefix##_ne, lhs, !=) \
    REL(prefix##_ge, lhs, >=) \
    REL(prefix##_gt, lhs, >)

ALL(plain, x & MASK)
ALL(displaced, (x + 7UL) & MASK)

/* A single conditional store permits the one-word skip form. */
#define SKIP(name, lhs, op) \
    static NOINLINE void name(unsigned long x, int y) \
    { if ((int)(lhs) op y) selected = 0; }
SKIP(plain_skip, x & MASK, <)
SKIP(displaced_skip, (x + 7UL) & MASK, >)

#define BIT(fn, bit) ((unsigned int)fn(x,y) << (bit))
#define RESULT(prefix) (BIT(prefix##_lt,0) | BIT(prefix##_le,1) \
    | BIT(prefix##_eq,2) | BIT(prefix##_ne,3) \
    | BIT(prefix##_ge,4) | BIT(prefix##_gt,5))

static NOINLINE int check(unsigned long x, int y,
                          unsigned int a, unsigned int b)
{
    if (RESULT(plain) != a) return 1;
    if (RESULT(displaced) != b) return 2;
    selected = 1;
    plain_skip(x, y);
    if (selected != (int)((a & 1U) ^ 1U)) return 3;
    selected = 1;
    displaced_skip(x, y);
    if (selected != (int)(((b >> 5) & 1U) ^ 1U)) return 4;
    return 0;
}

/* LT: 013, EQ: 026, GT: 070. No comparison-derived oracle. */
static const struct trial {
    unsigned long x;
    int y;
    unsigned int plain, displaced;
} trials[] = {
    { 10UL, 20, 013, 013 },
    { 10UL, 12, 013, 070 },
    { 10UL, 10, 026, 070 },
    { 10UL, 17, 013, 026 },
    { 10UL, 0, 070, 070 },
    { 0UL, -1, 070, 070 },
    { 0777777UL, 6, 070, 026 },
    { 0777777UL, 0777777, 026, 013 },
    { 0777771UL, 0, 070, 026 },
    { 0400000000010UL, 15, 013, 026 },
    { 0777777777777UL, 7, 070, 013 },
    { 01000000UL, 01000000, 013, 013 }
};

int main(void)
{
    unsigned int i;
    int r;
    for (i = 0; i < sizeof(trials)/sizeof(trials[0]); ++i) {
        r = check(trials[i].x, trials[i].y,
                  trials[i].plain, trials[i].displaced);
        if (r != 0) {
            fail_id = 4*i + r;
            return 1;
        }
    }
    fail_id = 0;
    return 0;
}
