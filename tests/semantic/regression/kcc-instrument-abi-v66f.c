/* Profiling must preserve all arguments/results and match normal returns,
** including the caller PC's PDP-10 instruction-pointer representation. */
#define NOINST __attribute__((no_instrument_function))
typedef void (*fnptr)(void);
static fnptr entries[16], parents[16];
static int depth, entered, exited, failed;
void __cpfn(fnptr, fnptr) NOINST;
void __cpfx(fnptr, fnptr) NOINST;
void __cpfn(fnptr f, fnptr p)
{
    if (depth >= 16) { failed = 1; return; }
    entries[depth] = f;
    parents[depth++] = p;
    ++entered;
    if (((unsigned long)p >> 18) != 01100 ||
        ((unsigned long)p & 0777777UL) == 0) failed = 2;
}
void __cpfx(fnptr f, fnptr p)
{
    if (depth <= 0) { failed = 3; return; }
    --depth;
    if (entries[depth] != f || parents[depth] != p) failed = 4;
    ++exited;
}
static int sum5(int a, int b, int c, int d, int e)
{
    return a + 2*b + 3*c + 4*d + 5*e;
}
static int tail(int a, int b, int c, int d, int e)
{
    return sum5(a,b,c,d,e);
}
static long long wide(long long a, long long b)
{
    return a+b;
}
struct four { int a,b,c,d; };
struct five { int a,b,c,d,e; };
static struct four quad(int a, int b, int c, int d)
{
    struct four q;
    q.a=a; q.b=b; q.c=c; q.d=d;
    return q;
}
static struct five large(int a, int b, int c, int d)
{
    struct five q;
    q.a=a; q.b=b; q.c=c; q.d=d; q.e=a+d;
    return q;
}
static int recurse(int n)
{
    if (n <= 0) return 7;
    return recurse(n-1) + n;
}
static int variable(int n)
{
    int a[n];
    int i;
    for (i=0;i<n;++i) a[i]=i+2;
    return a[n-1];
}
static void fallthrough(void) { ++failed; --failed; }
static int plain(int a) __attribute__((__no_instrument_function__));
static int plain(int a) { return a+1; }
int main(void) NOINST;
int main(void)
{
    struct four q;
    struct five z;
    if (entered || exited) return 10;
    if (tail(1,2,3,4,5)!=55) return 11;
    if (wide(68719476735LL, -2LL)!=68719476733LL) return 12;
    q=quad(11,12,13,14);
    if (q.a!=11 || q.b!=12 || q.c!=13 || q.d!=14) return 13;
    z=large(21,22,23,24);
    if (z.a!=21 || z.b!=22 || z.c!=23 || z.d!=24 || z.e!=45) return 14;
    if (recurse(3)!=13) return 15;
    if (variable(7)!=8) return 16;
    fallthrough();
    if (plain(9)!=10) return 17;
    if (failed || depth || entered!=11 || exited!=11) return 18+failed;
    return 0;
}
