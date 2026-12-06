/* Exercise the runtime's explicit noncanonical input contract through
   direct helper calls, not C arithmetic on noncanonical representations.
   The two inputs differ in exponent by 61 but nearly cancel. */
typedef union { double d; unsigned int w[2]; } D;
extern double __muldf3(double,double);
extern double __divdf3(double,double);
extern double __adddf3(double,double);
extern double __subdf3(double,double);
extern double __negdf2(double);
static volatile D a,b;
volatile unsigned fail_id;
static int same(double x,unsigned int hi,unsigned int lo)
{
    D d;
    d.d=x;
    return d.w[0]==hi && d.w[1]==lo;
}
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return (n); } while (0)
int main(void)
{
    a.w[0]=0201000000000U; a.w[1]=1;
    b.w[0]=0201400000000U; b.w[1]=0;
    CHECK(1,same(__muldf3(a.d,b.d),0104400000000U,0));
    CHECK(2,same(__divdf3(a.d,b.d),0104400000000U,0));
    CHECK(3,same(__divdf3(a.d,a.d),0201400000000U,0));
    b.w[0]=0104400000000U; b.w[1]=1;
    CHECK(4,same(__subdf3(a.d,b.d),0770400000000U,0400000000000U));
    CHECK(5,same(__negdf2(a.d),0673400000000U,0400000000000U));
    /* Zero fraction, nonzero exponent, alternate continuation sign. */
    b.w[0]=0201000000000U; b.w[1]=0400000000000U;
    CHECK(6,same(__muldf3(a.d,b.d),0,0));
    CHECK(7,same(__divdf3(a.d,b.d),0,0));
    CHECK(8,same(__adddf3(a.d,b.d),0104400000000U,0));
    fail_id=0;
    return 0;
}
