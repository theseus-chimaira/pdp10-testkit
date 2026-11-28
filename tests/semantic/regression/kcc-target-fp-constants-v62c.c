/* Target-width literal and constant arithmetic regression.
 * Both static and executable expressions must retain low D bits. */
typedef unsigned long W;
typedef union { double d; W w[2]; } D;
typedef union { float f; W w; } F;
static const D lit = {1.0000000000000000004336808689942017736029811203479766845703125};
static const D hex = {0x1.0000000000000008p0};
static const D neg = {-0x1.0000000000000008p0};
static const D sum = {1.0+0x1p-61};
static const D sub = {0x1.0000000000000008p0-1.0};
static const D prod = {0x1.0000000000000008p0*2.0};
static const D quot = {0x1.0000000000000008p0/2.0};
static const F rounded = {1.00000000745058059692382812500000000000001F};
static volatile D x,y;
static volatile unsigned check_id;
int main(void)
{
    D z;
    check_id=1;
    if (lit.w[0]!=0201400000000UL || lit.w[1]!=1) return 1;
    if (hex.w[0]!=lit.w[0] || hex.w[1]!=1) return 2;
    if (neg.w[0]!=0576377777777UL || neg.w[1]!=0777777777777UL) return 3;
    check_id=4;
    if (sum.w[0]!=lit.w[0] || sum.w[1]!=1) return 4;
    if (sub.w[0]!=0104400000000UL || sub.w[1]!=0) return 5;
    if (prod.w[0]!=0202400000000UL || prod.w[1]!=1) return 6;
    if (quot.w[0]!=0200400000000UL || quot.w[1]!=1) return 7;
    if (rounded.w!=0201400000001UL) return 8;
    if (!(0x1.0000000000000008p0>1.0)) return 9;
    if ((int)0x1.fffffffffffffffp0!=1) return 10;
    if ((int)-0x1.fffffffffffffffp0!=-1) return 11;
    check_id=12;
    x.d=35.7; y.d=45.0;
    z.d=(35.7*100.0)/45.0;
    if (z.d!=(x.d*100.0)/y.d) return 12;
    check_id=13;
    x.d=0x1.0000000000000008p0;
    y.d=1.0;
    if (x.d-y.d!=sub.d) return 13;
    check_id=0;
    return 0;
}
