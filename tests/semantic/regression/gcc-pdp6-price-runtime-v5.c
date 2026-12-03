/* Runtime division: independently calculated unsigned 71-bit results. */
volatile int __test_exit, fail_id;
typedef unsigned long long wide;
static volatile wide inputs[][2] = {
    {00ULL, 01ULL},
    {021ULL, 03ULL},
    {0377777777777777777777777ULL, 045ULL},
    {0177777777777777777777777ULL, 0400000000001ULL},
    {0200000000000000000000021ULL, 0100000000000000000000003ULL},
    {0377777777777777777777777ULL, 0200000000000000000000001ULL},
    {04432126361152746757ULL, 01000000000000ULL},
};
static const wide expected[][4] = {
    {00ULL, 00ULL, 00ULL, 00ULL},
    {05ULL, 02ULL, 00ULL, 021ULL},
    {06726371051406726371051ULL, 022ULL, 06726371051406726371051ULL, 022ULL},
    {0377777777777ULL, 00ULL, 03353174424603353174424ULL, 033ULL},
    {02ULL, 013ULL, 03353174424603353174425ULL, 010ULL},
    {01ULL, 0177777777777777777777776ULL, 06726371051406726371051ULL, 022ULL},
    {04432126ULL, 0361152746757ULL, 076764377463245301ULL, 012ULL},
};
static wide __attribute__((noinline)) quo(wide a, wide b) { return a/b; }
static wide __attribute__((noinline)) rem(wide a, wide b) { return a%b; }
static wide __attribute__((noinline)) quo37(wide a) { return a/37ULL; }
static wide __attribute__((noinline)) rem37(wide a) { return a%37ULL; }
static long long __attribute__((noinline)) sq(long long a,long long b) { return a/b; }
static long long __attribute__((noinline)) sr(long long a,long long b) { return a%b; }
static volatile signed char bytes[] = {-256, -7, 0, 7, 255};
static volatile unsigned char ubytes[] = {0, 1, 255, 256, 511};
static int __attribute__((noinline)) sload(volatile signed char *p) { return *p; }
static unsigned __attribute__((noinline)) uload(volatile unsigned char *p) { return *p; }
static int __attribute__((noinline)) nextload(volatile signed char *p) { return *++p; }
int main(void)
{
    unsigned i;
    wide a,b;
    fail_id=0;
    for (i=0;i<sizeof inputs/sizeof inputs[0];++i) {
        a=inputs[i][0]; b=inputs[i][1];
        if (quo(a,b)!=expected[i][0]) { fail_id=4*i+1; return 1; }
        if (rem(a,b)!=expected[i][1]) { fail_id=4*i+2; return 1; }
        if (quo37(a)!=expected[i][2]) { fail_id=4*i+3; return 1; }
        if (rem37(a)!=expected[i][3]) { fail_id=4*i+4; return 1; }
    }
    if (sq(-123456789012345LL,37LL)!=-3336669973306LL) { fail_id=40; return 1; }
    if (sr(-123456789012345LL,37LL)!=-23LL) { fail_id=41; return 1; }
    if (sload(bytes)!=-256 || sload(bytes+4)!=255) { fail_id=42; return 1; }
    if (uload(ubytes+3)!=256U || uload(ubytes+4)!=511U) { fail_id=43; return 1; }
    if (nextload(bytes)!=-7) { fail_id=44; return 1; }
    return 0;
}
