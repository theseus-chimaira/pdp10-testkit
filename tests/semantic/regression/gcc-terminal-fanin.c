/* Each terminating edge must preserve its result and call count. */
#define NI __attribute__((noinline))
volatile unsigned calls;
static unsigned NI observe(unsigned value)
{
    ++calls;
    return value;
}
static unsigned NI check_chain(unsigned a, unsigned b, unsigned c)
{
    if (observe(a) != 3) return 1;
    if (observe(b) != 5) return 1;
    if (observe(c) != 7) return 1;
    return 0;
}
static unsigned NI check_direct(unsigned a, unsigned b, unsigned c)
{
    if (observe(a) == 0) return 1;
    if (observe(b) == 0) return 1;
    if (observe(c) == 0) return 1;
    return 0;
}
int main(void)
{
    unsigned i, expected, n;
    for (i = 0; i != 8; ++i) {
        expected = 0;
        n = 3;
        if (!(i & 1)) expected = n = 1;
        else if (!(i & 2)) expected = n = 2;
        else if (!(i & 4)) expected = n = 3;
        calls = 0;
        if (check_chain((i & 1) ? 3 : 0, (i & 2) ? 5 : 0,
                        (i & 4) ? 7 : 0) != (expected != 0))
            return 1;
        if (calls != n) return 2;
        calls = 0;
        if (check_direct(i & 1, i & 2, i & 4) != (expected != 0))
            return 3;
        if (calls != n) return 4;
    }
    return 0;
}
