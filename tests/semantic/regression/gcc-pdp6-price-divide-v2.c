/* GCC signed Type 166 DIV and remainder expansion regression. */
volatile int __test_exit, fail_id;
static volatile long inputs[][2] = {
    {(-0400000000000L), 1L},
    {(-0400000000000L), 3L},
    {(-0400000000000L), -3L},
    {34359738367L, -1L},
    {34359738367L, 7L},
    {-1234567L, 19L},
    {1234567L, -19L},
    {-1L, 7L},
    {0L, -7L},
    {11219468956L, 123L},
};
static const long expected[][4] = {
    {(-0400000000000L), 0L, -11453246122L, -2L},
    {-11453246122L, -2L, -11453246122L, -2L},
    {11453246122L, -2L, -11453246122L, -2L},
    {-34359738367L, 0L, 11453246122L, 1L},
    {4908534052L, 3L, 11453246122L, 1L},
    {-64977L, -4L, -411522L, -1L},
    {-64977L, 4L, 411522L, 1L},
    {0L, -1L, 0L, -1L},
    {0L, 0L, 0L, 0L},
    {91215194L, 94L, 3739822985L, 1L},
};

static long __attribute__((noinline)) quo(long a, long b) { return a/b; }
static long __attribute__((noinline)) rem(long a, long b) { return a%b; }
static long __attribute__((noinline)) quo3(long a) { return a/3; }
static long __attribute__((noinline)) rem3(long a) { return a%3; }

int main(void)
{
    unsigned i;
    long a,b;
    fail_id = 0;
    for (i=0; i<sizeof inputs/sizeof inputs[0]; ++i) {
        a=inputs[i][0]; b=inputs[i][1];
        if (quo(a,b) != expected[i][0]) {
            fail_id=(int)(4*i+1); return 1;
        }
        if (rem(a,b) != expected[i][1]) {
            fail_id=(int)(4*i+2); return 1;
        }
        if (quo3(a) != expected[i][2]) {
            fail_id=(int)(4*i+3); return 1;
        }
        if (rem3(a) != expected[i][3]) {
            fail_id=(int)(4*i+4); return 1;
        }
    }
    return 0;
}
