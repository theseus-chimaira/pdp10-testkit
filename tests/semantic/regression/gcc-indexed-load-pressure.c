/* Repeated indexed word loads in a long, early-exit comparison chain.
   An available load is not necessarily cheaper to hold across every
   subsequent comparison than to load locally on a small accumulator
   machine.  Cover the complete success path, both early-exit results,
   the last group, signed comparisons and aliasing input pointers. */
extern void abort(void);

static volatile int seed = -7;
static int x[32], y[32];

#define CMP(a, b) do { if ((a) > (b)) return 1; \
                       if ((a) < (b)) return -1; } while (0)
#define CMP4(a, b) CMP((a)[0], b); CMP((a)[1], b); \
                   CMP((a)[2], b); CMP((a)[3], b)
#define CMP16(a, b) CMP4(a, (b)[0]); CMP4(a, (b)[1]); \
                    CMP4(a, (b)[2]); CMP4(a, (b)[3])
#define CMP64(a, b) CMP16(a, b); CMP16((a)+4, b); \
                    CMP16((a)+8, b); CMP16((a)+12, b)
#define CMP256(a, b) CMP64(a, b); CMP64(a, (b)+4); \
                     CMP64(a, (b)+8); CMP64(a, (b)+12)

int __attribute__((noinline))
compare(const int *a, const int *b)
{
    CMP256(a, b);
    CMP256(a+16, b);
    CMP256(a, b+16);
    CMP256(a+16, b+16);
    return 0;
}

int
main(void)
{
    int i, value = seed;

    for (i = 0; i < 32; ++i)
        x[i] = y[i] = value;
    if (compare(x, y) != 0 || compare(x, x) != 0)
        abort();
    x[31] = value + 1;
    if (compare(x, y) != 1)
        abort();
    x[31] = value - 1;
    if (compare(x, y) != -1)
        abort();
    x[31] = value;
    y[31] = value - 1;
    if (compare(x, y) != 1)
        abort();
    y[31] = value + 1;
    if (compare(x, y) != -1)
        abort();
    return 0;
}
