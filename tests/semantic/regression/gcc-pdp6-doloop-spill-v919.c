/* A memory-home parameter must retain both D-format limbs, its
 * packed byte stride and all guards, without modifying the caller. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector, __test_exit;
static volatile double values[]={0.0,1.25,-1.5,1024.125,-0.0625};
struct cell {
    unsigned before:9;
    double d;
    unsigned after:9;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static struct outer g;
union words { double d; unsigned long w[2]; };
static int NI eq(double x,double y)
{
    union words a,b;
    a.d=x;b.d=y;
    return a.w[0]==b.w[0] && a.w[1]==b.w[1];
}
#define PARAM(T,N) \
static int NI N(T struct outer p,unsigned i,double v,double initial) \
{ \
    int j; unsigned n=i; \
    fail_id=1; \
    if(!eq((p.a[n++].d=v),v) || n!=i+1)return 1; \
    fail_id=2; \
    if(p.head!=0123456701234U || p.tail!=0765432107654U)return 1; \
    for(j=0;j<4;++j) \
        if(p.a[j].before!=010+j || p.a[j].after!=020+j || \
           !eq(p.a[j].d,j==i?v:initial))return 1; \
    return 0; \
}
PARAM(,plain)
PARAM(volatile,qualified)
int main(void)
{
    int i,j,k;
    double initial=values[1],v;
    g.head=0123456701234U;g.tail=0765432107654U;
    for(j=0;j<4;++j) {
        g.a[j].before=010+j;g.a[j].after=020+j;g.a[j].d=initial;
    }
    for(k=0;k<(int)(sizeof(values)/sizeof(values[0]));++k) {
        v=values[k];
        for(i=0;i<4;++i) {
            selector=i;
            if(plain(g,selector,v,initial) || qualified(g,selector,v,initial))return 1;
            fail_id=3;
            if(g.head!=0123456701234U || g.tail!=0765432107654U)return 1;
            for(j=0;j<4;++j)
                if(g.a[j].before!=010+j || g.a[j].after!=020+j ||
                   !eq(g.a[j].d,initial))return 1;
        }
    }
    fail_id=0;return 0;
}
