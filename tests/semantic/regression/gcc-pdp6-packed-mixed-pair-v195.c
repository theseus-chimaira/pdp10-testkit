/* A 90-bit packed record has a ten-byte (non-word) array stride.
 * The enclosing record has a word address. Use valid finite doubles
 * and compare independent physical representations as well as values. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector, row_index;
static volatile double values[]={0.0,1.25,-1.5,1024.125,-0.0625};
struct cell {
    unsigned before:9;
    double d;
    unsigned after:9;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static struct outer g[2];
union words { double d; unsigned long w[2]; };

static double NI put(unsigned i,unsigned j,double v)
{
    return g[i].a[j].d=v;
}
static double NI get(unsigned i,unsigned j)
{
    return g[i].a[j].d;
}
static double NI indirect(struct outer *p,unsigned i,unsigned j,double v)
{
    unsigned x=i,y=j;
    double r=(p[x++].a[y++].d=v);
    if(x!=i+1 || y!=j+1)return -99.0;
    return r;
}
static int NI eq(double x,double y)
{
    union words a,b;
    a.d=x;b.d=y;
    return a.w[0]==b.w[0] && a.w[1]==b.w[1];
}
int main(void)
{
    unsigned i,j,k,x,y;
    double v,initial=values[1];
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
        }
    }
    fail_id=0;return 0;
}
