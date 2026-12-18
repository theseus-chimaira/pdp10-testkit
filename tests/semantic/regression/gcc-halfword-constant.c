/* A right-half OR after narrow promotion is not a left-half replacement. */
#define NI __attribute__((noinline))

static volatile unsigned int seed;
static unsigned int NI right_or(unsigned short x)
{
    return x | 0123456U;
}

static int NI signed_or(short x)
{
    return x | 01234;
}

static unsigned int NI replace_left(unsigned int x)
{
    return (x & 0777777U) | 0123456000000U;
}

static unsigned int NI mixed_halves(unsigned int x)
{
    return (x & 0777777U) | 0123456001234U;
}

int main(void)
{
    seed = 0765432000000U;
    if (right_or((unsigned short)seed) != 0123456U)
        return 1;
    seed = 0765432400000U;
    if (right_or((unsigned short)seed) != 0523456U)
        return 2;
    seed = 0000000004000U;
    if (signed_or((short)seed) != 05234)
        return 3;
    if (signed_or(-1) != -1)
        return 4;
    seed = 0765432054321U;
    if (replace_left(seed) != 0123456054321U)
        return 5;
    if (mixed_halves(seed) != 0123456055335U)
        return 6;
    return 0;
}
