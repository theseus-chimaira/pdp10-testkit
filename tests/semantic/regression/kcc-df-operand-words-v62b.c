/* Double constant pairs must retain both target words across
 * register/stack argument splitting and static initialization.
 * These literals are exactly representable even in host binary64;
 * this test isolates transport from lexer and arithmetic precision. */
typedef unsigned long W;
typedef union { double d; W w[2]; } Image;
static const Image a = { 0x1.0000000000001p0 };
static const Image b = { 0x1.0000000000002p0 };
static const Image c = { -0x1.0000000000001p0 };
static const Image d = { 0x1.0000000000001p1 };
static volatile W check_hi;
static volatile W check_lo;
static int check(int n, int m, int k, double v)
{
    Image i;
    i.d = v;
    return n == 11 && m == 22 && k == 33 &&
           i.w[0] == check_hi && i.w[1] == check_lo;
}
static int both(int n, int m, int k, int l, double u, double v)
{
    Image i,j;
    i.d = u; j.d = v;
    return n == 11 && m == 22 && k == 33 && l == 44 &&
           i.w[0] == 0201400000000UL && i.w[1] == 01000UL &&
           j.w[0] == 0201400000000UL && j.w[1] == 02000UL;
}
int main(void)
{
    if (a.w[0]!=0201400000000UL || a.w[1]!=01000UL) return 1;
    if (b.w[0]!=0201400000000UL || b.w[1]!=02000UL) return 2;
    if (c.w[0]!=0576377777777UL || c.w[1]!=0777777777000UL) return 3;
    if (d.w[0]!=0202400000000UL || d.w[1]!=01000UL) return 4;
    check_hi=0201400000000UL; check_lo=01000UL;
    if (!check(11,22,33,0x1.0000000000001p0)) return 5;
    check_lo=02000UL;
    if (!check(11,22,33,0x1.0000000000002p0)) return 6;
    if (!both(11,22,33,44,0x1.0000000000001p0,
             0x1.0000000000002p0)) return 7;
    return 0;
}
