/* A 54-bit packed record has a six-byte (non-word) array stride.
 * The enclosing record has a word address. Use valid finite floats
 * and compare independent physical representations as well as values. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector, row_index;
static volatile float values[]={0.0,1.25,-1.5,1024.125,-0.0625};
struct cell {
    unsigned before:9;
    float d;
    unsigned after:9;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
union storage { struct outer r[2]; unsigned long raw[16]; };
static volatile union storage store;
#define g store.r
union words { float d; unsigned long w; };

static float NI put(unsigned i,unsigned j,float v)
{
    return g[i].a[j].d=v;
}
static float NI get(unsigned i,unsigned j)
{
    return g[i].a[j].d;
}
static float NI indirect(volatile struct outer *p,unsigned i,unsigned j,float v)
{
    unsigned x=i,y=j;
    float r=(p[x++].a[y++].d=v);
    if(x!=i+1 || y!=j+1)return -99.0;
    return r;
}
static int NI eq(float x,float y)
{
    union words a,b;
    a.d=x;b.d=y;
    return a.w==b.w;
}
/* Model the declared packed bit coordinates without field extraction.
 * Every cell is exactly 54 bits; each enclosing row is eight words. */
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
static int NI physical(unsigned i,unsigned j,float v,float initial)
{
    unsigned x,y,n;
    unsigned long expected[8];
    union words d;
    for(x=0;x<2;++x) {
        for(n=0;n<8;++n)expected[n]=0;
        expected[0]=0123456701234UL+x;
        expected[7]=0765432107654UL-x;
        for(y=0;y<4;++y) {
            unsigned pos=36+54*y;
            d.d=x*4+y<=i*4+j?v:initial;
            insert(expected,pos,9,010+x*4+y);
            insert(expected,pos+9,36,d.w);
            insert(expected,pos+45,9,020+x*4+y);
        }
        for(n=0;n<8;++n)
            if(store.raw[x*8+n]!=expected[n])return 0;
    }
    return 1;
}
int main(void)
{
    unsigned i,j,k,x,y;
    float v,initial=values[1];
    fail_id=4;if(sizeof(struct cell)!=6 || sizeof(struct outer)!=32)return 1;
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
            fail_id=1;
            if(!eq(put(row_index,selector,v),v) ||
               !eq(get(row_index,selector),v))return 1;
            fail_id=2;
            if(!eq(indirect(g,row_index,selector,v),v))return 1;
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
