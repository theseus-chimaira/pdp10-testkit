/* Variable word-stride subobjects of enclosing memory-home parameters
 * and indirect roots. Check byte slices, aliasing and single evaluation. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct item { unsigned head; struct rec r; unsigned tail; };
struct box { unsigned first; struct item a[2]; unsigned last; };
static struct box b;
static unsigned NI update(volatile struct box *p,unsigned i,unsigned v)
{
    volatile struct box *volatile saved=p;
    unsigned n=i;
    fail_id=1;
    if((saved->a[n++].r.word=v)!=v || n!=i+1)return ~v;
    fail_id=2;
    return saved->a[i].r.word;
}
static unsigned NI param(volatile struct box p,unsigned i,unsigned v)
{
    unsigned n=i,j;
    fail_id=3;
    if((p.a[n++].r.word=v)!=v || n!=i+1)return ~v;
    fail_id=4;
    if(p.first!=0123456701234U || p.last!=0765432107654U)return ~v;
    for(j=0;j<2;++j)
        if(p.a[j].head!=0111+j || p.a[j].tail!=0222+j ||
           p.a[j].r.before!=0333+j || p.a[j].r.after!=0444+j ||
           p.a[j].r.word!=(j==i?v:j+1))return ~v;
    return p.a[i].r.word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned k,i,j,v;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        b.first=0123456701234U; b.last=0765432107654U;
        for(j=0;j<2;++j) {
            b.a[j].head=0111+j; b.a[j].tail=0222+j;
            b.a[j].r.before=0333+j; b.a[j].r.after=0444+j;
            b.a[j].r.word=j+1;
        }
        for(i=0;i<2;++i) {
            selector=i;
            if(param(b,selector,v)!=v)return 1;
            fail_id=5;
            if(b.a[0].r.word!=1 || b.a[1].r.word!=2)return 1;
        }
        for(i=0;i<2;++i) {
            selector=i;
            if(update(&b,selector,v)!=v)return 1;
            fail_id=6;
            if(b.first!=0123456701234U || b.last!=0765432107654U)return 1;
            for(j=0;j<2;++j)
                if(b.a[j].head!=0111+j || b.a[j].tail!=0222+j ||
                   b.a[j].r.before!=0333+j || b.a[j].r.after!=0444+j ||
                   b.a[j].r.word!=(j<=i?v:j+1))return 1;
        }
    }
    fail_id=0;return 0;
}
