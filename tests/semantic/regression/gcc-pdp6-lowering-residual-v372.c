/* Natural C witnesses for residual lowering generators.  Each operation
   crosses a non-inlined call boundary; the guest checks fixed results.
   The two integer ABIs share the same small, exactly represented values. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned u = 19, v = 7;
static volatile int a = -19, b = 7;
static volatile long long wide = -1234567LL;
static volatile unsigned long long uwide = 1234567ULL;
static volatile float f = 13.75f;
static volatile double d = 13.75;
static unsigned words[12];
static unsigned char narrow;
static unsigned short half;
static volatile unsigned index_value = 1;

int NI lt(int x, int y) { return x < y; }
int NI le(int x, int y) { return x <= y; }
int NI ge(int x, int y) { return x >= y; }
int NI ugt(unsigned x, unsigned y) { return x > y; }
int NI uge(unsigned x, unsigned y) { return x >= y; }
unsigned NI umax(unsigned x, unsigned y) { return x > y ? x : y; }
unsigned NI umin(unsigned x, unsigned y) { return x < y ? x : y; }
long long NI product(int x, int y) { return (long long)x * y; }
long long NI divide(long long x, long long y) { return x / y; }
unsigned NI divmod(unsigned x, unsigned y) { return (x / y) * 100 + x % y; }
unsigned short NI shr(unsigned short x, unsigned y) { return x >> y; }
short NI sar(short x, unsigned y) { return x >> y; }
unsigned NI ror(unsigned x) { return (x >> 5) | (x << 31); }
int NI to_int(float x) { return (int)x; }
unsigned NI to_uint(float x) { return (unsigned)x; }
float NI from_int(int x) { return (float)x; }
float NI from_uint(unsigned x) { return (float)x; }
float NI from_ull(unsigned long long x) { return (float)x; }
double NI double_ull(unsigned long long x) { return (double)x; }
double NI scale(double x) { return x * 8.0; }
void NI clear_words(unsigned *p) { __builtin_memset(p, 0, 12 * sizeof *p); }
void NI narrow_store(unsigned x) { narrow = (unsigned char)x; }
void NI half_store(unsigned x) { half = (unsigned short)x; }
unsigned NI exchange(unsigned *p, unsigned *q) { unsigned t = *p; *p = *q; *q = t; return *p; }
/* GNU label values are a supported GCC C extension. */
int NI dispatch(unsigned x)
{
    static void *const targets[] = { &&zero, &&one };
    if (x > 1) return -1;
    goto *targets[x];
zero: return 23;
one: return 37;
}
int main(void)
{
    unsigned i;
    fail_id = 1;
    if (!lt(a,b) || !le(a,b) || ge(a,b) || !ugt(u,v) || !uge(u,v)) return 1;
    if (lt(b,a) || le(b,a) || !ge(b,a) || ugt(v,u) || uge(v,u)) return 1;
    if (!le(b,b) || !ge(b,b) || !uge(u,u)) return 1;
    fail_id = 2;
    if (umax(u,v) != 19 || umin(u,v) != 7 || umax(v,u) != 19 || umin(v,u) != 7) return 2;
    fail_id = 3;
    if (product(a,b) != -133LL || divide(wide,b) != -176366LL || divmod(u,v) != 205) return 3;
    fail_id = 4;
    if (shr(0400000U,3) != 040000U || sar(-64,3) != -8 || ror(u) != 0460000000000U) return 4;
    fail_id = 5;
    if (to_int(f) != 13 || to_uint(f) != 13 || from_int(a) != -19.0f || from_uint(u) != 19.0f) return 5;
    if (from_ull(uwide) != 1234567.0f || double_ull(uwide) != 1234567.0 || scale(d) != 110.0) return 5;
    fail_id = 6;
    for (i=0;i<12;i++) words[i]=i+1;
    clear_words(words);
    for (i=0;i<12;i++) if (words[i]) return 6;
    narrow_store(01777U); half_store(01777777U);
    if (narrow != 0777U || half != 0777777U) return 6;
    words[0]=23; words[1]=37;
    if (exchange(words, words+1)!=37 || words[1]!=23 || dispatch(index_value)!=37 || dispatch(0)!=23) return 6;
    fail_id = 0;
    return 0;
}
