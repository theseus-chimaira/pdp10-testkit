/* A word-addressed outer object contains a byte-stride packed array. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct cell { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static volatile struct outer g;
static unsigned NI put(unsigned i,unsigned v) { return g.a[i].word=v; }
static unsigned NI get(unsigned i) { return g.a[i].word; }
static unsigned NI indirect(volatile struct outer *p,unsigned i,unsigned v)
{
    volatile struct outer *volatile saved=p;
    unsigned n=i;
    if((saved->a[n++].word=v)!=v || n!=i+1)return ~v;
    return saved->a[i].word;
}
static unsigned NI param(volatile struct outer p,unsigned i,unsigned v)
{
    p.a[i].word=v;
    if(p.head!=0123456701234U || p.tail!=0765432107654U)return ~v;
    return p.a[i].word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    struct outer arg;
    unsigned i,j,k,v;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        g.head=arg.head=0123456701234U;g.tail=arg.tail=0765432107654U;
        for(j=0;j<4;++j) {
            g.a[j].before=arg.a[j].before=0100+j;
            g.a[j].after=arg.a[j].after=0200+j;
            g.a[j].word=arg.a[j].word=j+1;
        }
        for(i=0;i<4;++i) {
            selector=i;
            fail_id=1;if(put(selector,v)!=v || get(selector)!=v)return 1;
            fail_id=2;for(j=0;j<4;++j)
                if(g.a[j].before!=0100+j || g.a[j].after!=0200+j ||
                   g.a[j].word!=(j<=i?v:j+1))return 1;
            fail_id=3;if(indirect(&g,selector,~v)!=~v)return 1;
            fail_id=4;if(param(arg,selector,v)!=v)return 1;
            fail_id=5;if(g.head!=0123456701234U || g.tail!=0765432107654U ||
                         arg.a[i].word!=i+1)return 1;
            g.a[i].word=v;
        }
    }
    fail_id=0;return 0;
}
