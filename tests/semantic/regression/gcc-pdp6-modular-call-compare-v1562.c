/* Compare full unsigned words, including wrap, without relying on
 * the transformed expression for the expected result. */
#define NI __attribute__((noinline))
volatile unsigned value_v1562, calls_v1562, fail_id;
static unsigned NI result_v1562(void)
{
    ++calls_v1562;
    return value_v1562;
}
static int NI eq_minus_v1562(unsigned y)
{
    if (result_v1562() == 222U-y) return 1;
    return 0;
}
static int NI ne_minus_v1562(unsigned y)
{
    if (result_v1562() != 222U-y) return 1;
    return 0;
}
static int NI eq_plus_v1562(unsigned y)
{
    if (result_v1562() == y+17U) return 1;
    return 0;
}
static int NI ne_plus_v1562(unsigned y)
{
    if (result_v1562() != y+17U) return 1;
    return 0;
}
static int NI order_v1562(unsigned y)
{
    if (result_v1562() < 222U-y) return 1;
    return 0;
}
volatile unsigned expected_v1562;
int main(void)
{
    static const unsigned ys[]={0,1,16,17,18,221,222,223,0777777,
        01000000,0377777777777U,0400000000000U,0777777777776U,
        0777777777777U};
    unsigned i,j,y,w,x;
    for(i=0;i<sizeof(ys)/sizeof(ys[0]);i++) {
        y=ys[i];
        for(j=0;j<3;j++) {
            expected_v1562=222U-y;
            w=expected_v1562; x=w+j-1U; value_v1562=x;
            calls_v1562=0;
            fail_id=1; if(eq_minus_v1562(y)!=(x==w)) return 1;
            fail_id=2; if(ne_minus_v1562(y)!=(x!=w)) return 2;
            fail_id=3; if(order_v1562(y)!=(x<w)) return 3;
            fail_id=4; if(calls_v1562!=3) return 4;
            expected_v1562=y+17U;
            w=expected_v1562; x=w+j-1U; value_v1562=x;
            calls_v1562=0;
            fail_id=5; if(eq_plus_v1562(y)!=(x==w)) return 5;
            fail_id=6; if(ne_plus_v1562(y)!=(x!=w)) return 6;
            fail_id=7; if(calls_v1562!=2) return 7;
        }
    }
    fail_id=0; return 0;
}
