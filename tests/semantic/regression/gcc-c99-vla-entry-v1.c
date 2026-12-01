/* codegen-gcc-extra: "-std=iso9899:1999" "-pedantic-errors" "-ffreestanding" */
/* Prototype-only bounds never execute; late external inline providers
   must retain their own entry-bound expressions and parameter objects. */
volatile int fail_id;
static volatile int calls;
static int bound(int n) { ++calls; return n; }

inline int late(int n, int a[bound(n++)])
{
    return n + a[0];
}
extern inline int late(int n, int a[n]);

static int nested_proto(int n, int (*cb)(int a[bound(n)]))
{
    int a[2] = {5,6};
    return cb(a);
}
static int read_first(int *a) { return a[0]; }

static int prior(int n, int a[bound(n++)][bound(n)]);
static int prior(int n, int a[bound(n++)][3])
{
    return n*10 + a[1][2];
}

static int indirect(int n, int (*p)[n])
{
    return p[1][n-1] + sizeof(*p);
}

int main(void)
{
    int a[2][3]={{1,2,3},{4,5,6}};
    int (*volatile fp)(int,int *)=late;
    int (*rowfn)(int,int (*)[*])=indirect;
    fail_id=1;
    if (calls || late(1,a[0])!=3 || calls!=1) return 1;
    fail_id=2;
    if (fp(2,a[1])!=7 || calls!=2) return 2;
    fail_id=3;
    if (nested_proto(2,read_first)!=5 || calls!=2) return 3;
    fail_id=4;
    if (prior(2,a)!=36 || calls!=3) return 4;
    fail_id=5;
    if (rowfn(3,a)!=18 || calls!=3) return 5;
    fail_id=0;
    return 0;
}
