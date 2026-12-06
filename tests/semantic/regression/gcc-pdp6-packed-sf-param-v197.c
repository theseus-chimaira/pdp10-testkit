/* A memory-home parameter must retain the single-precision representation, its
 * packed byte stride and all guards, without modifying the caller. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector;
static volatile float values[]={0.0,1.25,-1.5,1024.125,-0.0625};
struct cell {
    unsigned before:9;
    float d;
    unsigned after:9;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static struct outer g;
static volatile struct cell named;
static struct cell contiguous[4];
union words { float d; unsigned long w; };
static int NI eq(float x,float y)
{
    union words a,b;
    a.d=x;b.d=y;
    return a.w==b.w;
}
#define PARAM(T,N) \
static int NI N(T struct outer p,unsigned i,float v,float initial) \
{ \
    unsigned j,n=i; \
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
/* Constant positions and a continuous packed root use the same raw
 * representation. Include ordinary assignment conversions and aliasing. */
static int NI roots(unsigned i, float v)
{
    struct cell local;
    struct cell *p = &local;
    fail_id=040;
    named.before=011; named.after=022;
    if(!eq((named.d=v),v) || !eq(named.d,v) ||
       named.before!=011 || named.after!=022)return 1;
    fail_id=041;
    local.before=013; local.after=024;
    p->d=v;
    if(!eq(local.d,v) || local.before!=013 || local.after!=024)return 1;
    fail_id=042;
    contiguous[i].before=015; contiguous[i].after=026;
    if(!eq((contiguous[i].d=local.d),v) ||
       !eq(contiguous[i].d,v) || contiguous[i].before!=015 ||
       contiguous[i].after!=026)return 1;
    fail_id=043;
    if(!eq((contiguous[i].d=17),17.0f) ||
       !eq((named.d=-1.25),-1.25f) ||
       !eq(contiguous[i].d,17.0f) || !eq(named.d,-1.25f))return 1;
    return 0;
}
/* Known 36-bit words include nonzero low four bits. Neither the
 * numerical values nor the expected words depend on packed lowering. */
static unsigned long NI literal_word(int negative)
{
    union words a;
    if(negative)a.d=-1.00000001490116119384765625f;
    else a.d=1.00000001490116119384765625f;
    return a.w;
}
static float NI literal_float(int negative)
{
    union words a;
    if(negative)a.w=0576377777777UL;
    else a.w=0201400000001UL;
    return a.d;
}
int main(void)
{
    unsigned i,j,k;
    float initial=values[1],v;
    fail_id=050;
    if(literal_word(0)!=0201400000001UL ||
       literal_word(1)!=0576377777777UL)return 1;
    fail_id=051;
    if(!eq(literal_float(0),1.00000001490116119384765625f) ||
       !eq(literal_float(1),-1.00000001490116119384765625f))return 1;
    g.head=0123456701234U;g.tail=0765432107654U;
    for(j=0;j<4;++j) {
        g.a[j].before=010+j;g.a[j].after=020+j;g.a[j].d=initial;
    }
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        v=values[k];
        for(i=0;i<4;++i) {
            selector=i;
            fail_id=4;if(roots(selector,v))return 1;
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
