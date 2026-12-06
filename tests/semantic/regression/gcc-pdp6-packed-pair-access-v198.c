/* A 99-bit packed record has a eleven-byte (non-word) array stride.
 * The enclosing record has a word address. Use valid finite doubles
 * and compare independent physical representations as well as values. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector, row_index;
static volatile double values[]={0.0,1.25,-1.5,1024.125,-0.0625,1.0000000000000000004336808689942017736};
struct cell {
    unsigned before:9;
    double d;
    unsigned after:18;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
union storage { struct outer r[2]; unsigned long raw[26]; };
static volatile union storage store;
#define g store.r
union words { double d; unsigned long w[2]; };

static double NI put(unsigned i,unsigned j,double v)
{
    return g[i].a[j].d=v;
}
static double NI get(unsigned i,unsigned j)
{
    return g[i].a[j].d;
}
static double NI indirect(volatile struct outer *p,unsigned i,unsigned j,double v)
{
    unsigned x=i,y=j;
    double r=(p[x++].a[y++].d=v);
    if(x!=i+1 || y!=j+1)return -99.0;
    return r;
}
/* Constant indices exercise each residual position, including zero.
 * These separate functions also expose the volatile accesses in RTL. */
#define FIXED(N) \
static double NI put##N(double v) { return g[0].a[N].d=v; } \
static double NI get##N(void) { return g[0].a[N].d; }
FIXED(0)
FIXED(1)
FIXED(2)
FIXED(3)
static double NI fixed(unsigned j,double v)
{
    switch(j) {
    case 0: put0(v); return get0();
    case 1: put1(v); return get1();
    case 2: put2(v); return get2();
    default: put3(v); return get3();
    }
}
static double NI transfer(unsigned i,unsigned j)
{
    return g[i].a[j].d=g[i].a[j].d;
}
static double NI copy_field(unsigned i,unsigned dst,unsigned src)
{
    return g[i].a[dst].d=g[i].a[src].d;
}
static int NI eq(double x,double y)
{
    union words a,b;
    a.d=x;b.d=y;
    return a.w[0]==b.w[0] && a.w[1]==b.w[1];
}
/* Model the declared packed bit coordinates without field extraction.
 * Every cell is exactly 99 bits; each enclosing row is thirteen words. */
static void insert(unsigned long *words,unsigned pos,unsigned width,
                   unsigned long value)
{
    unsigned n;
    for(n=0;n<width;++n) {
        unsigned b=pos+n;
        unsigned long mask=1UL<<(35-b%36);
        if((value>>(width-1-n))&1UL)words[b/36]|=mask;
        else words[b/36]&=~mask;
    }
}
static int NI physical(unsigned i,unsigned j,double v,double initial)
{
    unsigned x,y,n;
    unsigned long expected[13];
    union words d;
    for(x=0;x<2;++x) {
        for(n=0;n<13;++n)expected[n]=0;
        expected[0]=0123456701234UL+x;
        expected[12]=0765432107654UL-x;
        for(y=0;y<4;++y) {
            unsigned pos=36+99*y;
            d.d=x*4+y<=i*4+j?v:initial;
            insert(expected,pos,9,010+x*4+y);
            insert(expected,pos+9,36,d.w[0]);
            insert(expected,pos+45,36,d.w[1]);
            insert(expected,pos+81,18,020+x*4+y);
        }
        for(n=0;n<13;++n)
            if(store.raw[x*13+n]!=expected[n])return 0;
    }
    return 1;
}
int main(void)
{
    unsigned i,j,k,x,y;
    double v,initial=values[1];
    fail_id=4;if(sizeof(struct cell)!=11 || sizeof(struct outer)!=52)return 1;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        v=values[k];
        for(x=0;x<2;++x) {
            g[x].head=0123456701234U+x;
            g[x].tail=0765432107654U-x;
            for(y=0;y<4;++y) {
                g[x].a[y].before=010+x*4+y;
                g[x].a[y].after=020+x*4+y;
                g[x].a[y].d=initial;
            }
        }
        for(i=0;i<2;++i)for(j=0;j<4;++j) {
            row_index=i;selector=j;
            fail_id=7;
            if(j && (!eq(copy_field(row_index,selector,selector-1),v)
                     || !physical(i,j,v,initial)))return 1;
            fail_id=1;
            if(!eq(put(row_index,selector,v),v) ||
               !eq(get(row_index,selector),v))return 1;
            fail_id=2;
            if(!eq(indirect(g,row_index,selector,v),v))return 1;
            fail_id=6;
            if(!i && !eq(fixed(selector,v),v))return 1;
            if(!eq(transfer(row_index,selector),v))return 1;
            fail_id=3;
            for(x=0;x<2;++x) {
                if(g[x].head!=0123456701234U+x ||
                   g[x].tail!=0765432107654U-x)return 1;
                for(y=0;y<4;++y)
                    if(g[x].a[y].before!=010+x*4+y ||
                       g[x].a[y].after!=020+x*4+y ||
                       !eq(g[x].a[y].d,x*4+y<=i*4+j?v:initial))return 1;
            }
            fail_id=5;if(!physical(i,j,v,initial))return 1;
        }
    }
    fail_id=0;return 0;
}
