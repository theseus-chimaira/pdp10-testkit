/* Exercise packed scalar subobjects of union roots without reading
 * inactive union members. The record member remains active throughout. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct item { unsigned head; struct rec r; unsigned tail; };
struct box { unsigned first; struct item a[2]; unsigned last; };
union overlay { struct box b; unsigned words[10]; };
static union overlay u[2];
static unsigned NI put(volatile union overlay *p,unsigned i,unsigned v)
{
    volatile union overlay *volatile saved=p;
    unsigned n=i;
    fail_id=1;
    if((saved->b.a[n++].r.word=v)!=v || n!=i+1)return ~v;
    fail_id=2;
    return saved->b.a[i].r.word;
}
static unsigned NI param(volatile union overlay p,unsigned i,unsigned v)
{
    unsigned n=i,j;
    fail_id=3;
    if((p.b.a[n++].r.word=v)!=v || n!=i+1)return ~v;
    fail_id=4;
    if(p.b.first!=0123456701234U || p.b.last!=0765432107654U)return ~v;
    for(j=0;j<2;++j)
        if(p.b.a[j].head!=0111+j || p.b.a[j].tail!=0222+j ||
           p.b.a[j].r.before!=0333+j || p.b.a[j].r.after!=0444+j ||
           p.b.a[j].r.word!=(j==i?v:j+1))return ~v;
    return p.b.a[i].r.word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned k,i,j,h,v;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        for(h=0;h<2;++h) {
            u[h].b.first=0123456701234U; u[h].b.last=0765432107654U;
            for(j=0;j<2;++j) {
                u[h].b.a[j].head=0111+j; u[h].b.a[j].tail=0222+j;
                u[h].b.a[j].r.before=0333+j; u[h].b.a[j].r.after=0444+j;
                u[h].b.a[j].r.word=j+1;
            }
        }
        for(i=0;i<2;++i) {
            selector=i;
            if(param(u[1],selector,v)!=v)return 1;
            fail_id=5;
            if(u[1].b.a[0].r.word!=1 || u[1].b.a[1].r.word!=2)return 1;
        }
        for(i=0;i<2;++i) {
            selector=i;
            if(put(u+selector,selector,v)!=v)return 1;
            fail_id=6;
            for(h=0;h<2;++h) {
                if(u[h].b.first!=0123456701234U || u[h].b.last!=0765432107654U)return 1;
                for(j=0;j<2;++j)
                    if(u[h].b.a[j].head!=0111+j || u[h].b.a[j].tail!=0222+j ||
                       u[h].b.a[j].r.before!=0333+j || u[h].b.a[j].r.after!=0444+j ||
                       u[h].b.a[j].r.word!=(h<=i && j==h?v:j+1))return 1;
            }
        }
    }
    fail_id=0;return 0;
}
