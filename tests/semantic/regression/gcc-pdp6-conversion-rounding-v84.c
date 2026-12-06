/* Exact bare-target conversion regressions.  Use physical words rather
   than floating comparison, which can hide noncanonical zero/sign bits. */
#define NI __attribute__((noinline))
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return (n); } while (0)
typedef union { double d; unsigned int w[2]; } D;
typedef union { float f; unsigned int w; } S;
static volatile D source;
static volatile unsigned long long input;
volatile unsigned fail_id;
static float NI narrow(double d) { return (float)d; }
static float NI qi_sf(unsigned long long n) { return (unsigned char)n; }
static double NI qi_df(unsigned long long n) { return (unsigned char)n; }
static float NI hi_sf(unsigned long long n) { return (unsigned short)n; }
static double NI hi_df(unsigned long long n) { return (unsigned short)n; }
static int NI sf_is(float v,unsigned w) { S s; s.f=v; return s.w==w; }
static int NI df_is(double v,unsigned h,unsigned l)
{
    D d; d.d=v; return d.w[0]==h && d.w[1]==l;
}
int main(void)
{
    source.w[0]=0201400000000U; source.w[1]=0200000000000U;
    CHECK(1,sf_is(narrow(source.d),0201400000000U)); /* even tie */
    source.w[1]=0200000000001U;
    CHECK(2,sf_is(narrow(source.d),0201400000001U)); /* sticky */
    source.w[0]=0576377777777U; source.w[1]=0577777777777U;
    CHECK(3,sf_is(narrow(source.d),0576377777777U)); /* negative */
    source.w[0]=0201777777777U; source.w[1]=0200000000000U;
    CHECK(4,sf_is(narrow(source.d),0202400000000U)); /* exponent carry */
    /* Redundant continuation sign must not affect narrowing. */
    source.w[0]=0576400000000U; source.w[1]=0;
    CHECK(11,sf_is(narrow(source.d),0576400000000U));
    source.w[0]=0201400000000U; source.w[1]=0600000000001U;
    CHECK(12,sf_is(narrow(source.d),0201400000001U));
    input=0;
    CHECK(5,sf_is(qi_sf(input),0) && df_is(qi_df(input),0,0));
    CHECK(6,sf_is(hi_sf(input),0) && df_is(hi_df(input),0,0));
    input=01000ULL;
    CHECK(7,sf_is(qi_sf(input),0) && df_is(qi_df(input),0,0));
    input=01000001ULL;
    CHECK(8,sf_is(hi_sf(input),0201400000000U) && df_is(hi_df(input),0201400000000U,0));
    input=0777ULL;
    CHECK(9,sf_is(qi_sf(input),0211777000000U) && df_is(qi_df(input),0211777000000U,0));
    input=0777777ULL;
    CHECK(10,sf_is(hi_sf(input),0222777777000U) && df_is(hi_df(input),0222777777000U,0));
    fail_id=0; return 0;
}
