/* GCC Type 166 constant multiplication: check full 36-bit results. */
volatile int __test_exit, fail_id;
static volatile unsigned inputs[] = {
    00U, 01U, 07U, 0377777777777U, 0400000000000U, 0777777777777U, 0525252525252U, 0123456701234U};
static const unsigned expected[][7] = {
    {00U, 00U, 00U, 00U, 00U, 00U, 00U},
    {015U, 023U, 027U, 035U, 045U, 052U, 0173U},
    {0133U, 0205U, 0241U, 0313U, 0403U, 0446U, 01535U},
    {0377777777763U, 0377777777755U, 0377777777751U, 0377777777743U, 0377777777733U, 0777777777726U, 0377777777605U},
    {0400000000000U, 0400000000000U, 0400000000000U, 0400000000000U, 0400000000000U, 00U, 0400000000000U},
    {0777777777763U, 0777777777755U, 0777777777751U, 0777777777743U, 0777777777733U, 0777777777726U, 0777777777605U},
    {0525252525242U, 0525252525236U, 0252525252506U, 0252525252502U, 0525252525222U, 0777777777744U, 0777777777656U},
    {076541320754U, 064172530624U, 0602466136004U, 0570117345654U, 024706360214U, 0666660666630U, 051605740364U},
};

static unsigned __attribute__((noinline)) mul13(unsigned x)
{
    return x * 13U;
}

static unsigned __attribute__((noinline)) mul19(unsigned x)
{
    return x * 19U;
}

static unsigned __attribute__((noinline)) mul23(unsigned x)
{
    return x * 23U;
}

static unsigned __attribute__((noinline)) mul29(unsigned x)
{
    return x * 29U;
}

static unsigned __attribute__((noinline)) mul37(unsigned x)
{
    return x * 37U;
}

static unsigned __attribute__((noinline)) mul42(unsigned x)
{
    return x * 42U;
}

static unsigned __attribute__((noinline)) mul123(unsigned x)
{
    return x * 123U;
}

int main(void)
{
    unsigned i, x;
    fail_id = 0;
    for (i = 0; i < sizeof inputs / sizeof inputs[0]; ++i) {
        x = inputs[i];
        if (mul13(x) != expected[i][0]) {
            fail_id = (int)(8*i+1); return 1;
        }
        if (mul19(x) != expected[i][1]) {
            fail_id = (int)(8*i+2); return 1;
        }
        if (mul23(x) != expected[i][2]) {
            fail_id = (int)(8*i+3); return 1;
        }
        if (mul29(x) != expected[i][3]) {
            fail_id = (int)(8*i+4); return 1;
        }
        if (mul37(x) != expected[i][4]) {
            fail_id = (int)(8*i+5); return 1;
        }
        if (mul42(x) != expected[i][5]) {
            fail_id = (int)(8*i+6); return 1;
        }
        if (mul123(x) != expected[i][6]) {
            fail_id = (int)(8*i+7); return 1;
        }
    }
    return 0;
}
