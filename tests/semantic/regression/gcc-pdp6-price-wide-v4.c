/* Native 71-bit arithmetic and shift boundary regression. */
volatile int __test_exit, fail_id;
typedef unsigned long long wide;
static volatile wide inputs[][2] = {
    {00ULL, 01ULL},
    {01ULL, 03ULL},
    {0377777777777ULL, 07ULL},
    {0400000000000ULL, 015ULL},
    {0777777777777ULL, 0400000000001ULL},
    {0177777777777777777777777ULL, 044321263611ULL},
    {0377777777777777777777777ULL, 04432126361152746757ULL},
    {044321263611527467570022ULL, 0432126361152746757ULL},
};
static const wide expected[][8] = {
    {01ULL, 0377777777777777777777777ULL, 00ULL, 00ULL, 00ULL, 00ULL, 00ULL, 00ULL},
    {04ULL, 0377777777777777777777776ULL, 03ULL, 020000ULL, 01000000000000ULL, 00ULL, 00ULL, 00ULL},
    {0400000000006ULL, 0377777777770ULL, 03377777777771ULL, 07777777777760000ULL, 0377777777777000000000000ULL, 0377777ULL, 00ULL, 00ULL},
    {0400000000015ULL, 0377777777763ULL, 06400000000000ULL, 010000000000000000ULL, 00ULL, 0400000ULL, 01ULL, 00ULL},
    {01400000000000ULL, 0377777777776ULL, 0377777777777ULL, 017777777777760000ULL, 0377777777777000000000000ULL, 0777777ULL, 01ULL, 00ULL},
    {0200000000000044321263610ULL, 0177777777777733456514166ULL, 0177777777777733456514167ULL, 0377777777777777777760000ULL, 0377777777777000000000000ULL, 0177777777777777777ULL, 0377777777777ULL, 0177777777777ULL},
    {04432126361152746756ULL, 0377773345651416625031020ULL, 0377773345651416625031021ULL, 0377777777777777777760000ULL, 0377777777777000000000000ULL, 0377777777777777777ULL, 0777777777777ULL, 0377777777777ULL},
    {044321715740110642537001ULL, 044320631463146314621043ULL, 0264602333245333031505316ULL, 025474232571573600440000ULL, 0127467570022000000000000ULL, 044321263611527467ULL, 0110642547423ULL, 044321263611ULL},
};
static wide __attribute__((noinline)) op0(wide a, wide b) { return a+b; }
static wide __attribute__((noinline)) op1(wide a, wide b) { return a-b; }
static wide __attribute__((noinline)) op2(wide a, wide b) { return a*b; }
static wide __attribute__((noinline)) op3(wide a, wide b) { return a<<13; }
static wide __attribute__((noinline)) op4(wide a, wide b) { return a<<36; }
static wide __attribute__((noinline)) op5(wide a, wide b) { return a>>18; }
static wide __attribute__((noinline)) op6(wide a, wide b) { return a>>35; }
static wide __attribute__((noinline)) op7(wide a, wide b) { return a>>36; }
int main(void)
{
    unsigned i;
    wide a,b;
    fail_id=0;
    for (i=0;i<sizeof inputs/sizeof inputs[0];++i) {
        a=inputs[i][0]; b=inputs[i][1];
        if (op0(a,b)!=expected[i][0]) { fail_id=8*i+1; return 1; }
        if (op1(a,b)!=expected[i][1]) { fail_id=8*i+2; return 1; }
        if (op2(a,b)!=expected[i][2]) { fail_id=8*i+3; return 1; }
        if (op3(a,b)!=expected[i][3]) { fail_id=8*i+4; return 1; }
        if (op4(a,b)!=expected[i][4]) { fail_id=8*i+5; return 1; }
        if (op5(a,b)!=expected[i][5]) { fail_id=8*i+6; return 1; }
        if (op6(a,b)!=expected[i][6]) { fail_id=8*i+7; return 1; }
        if (op7(a,b)!=expected[i][7]) { fail_id=8*i+8; return 1; }
    }
    return 0;
}
