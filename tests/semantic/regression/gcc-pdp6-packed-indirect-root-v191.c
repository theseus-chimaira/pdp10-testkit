/* A packed record reached through a word-addressed enclosing pointer. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct outer { unsigned head; struct rec r; unsigned tail; };
static struct outer a[2];

static unsigned NI put(volatile struct outer *p,unsigned v)
{
    volatile struct outer *volatile saved=p;
    return saved->r.word=v;
}
static unsigned NI get(volatile struct outer *p)
{
    volatile struct outer *volatile saved=p;
    return saved->r.word;
}
static unsigned NI indexed(volatile struct outer *p,unsigned i,unsigned v)
{
    return p[i].r.word=v;
}
static unsigned NI param(struct outer r,unsigned v)
{
    r.r.word=v;
    if(r.head!=0123456701234U || r.tail!=0765432107654U ||
       r.r.before!=0100 || r.r.after!=0200)return ~v;
    return r.r.word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned i,j,k,v;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        for(j=0;j<2;++j) {
            a[j].head=0123456701234U; a[j].tail=0765432107654U;
            a[j].r.before=0100+j; a[j].r.after=0200+j; a[j].r.word=0;
        }
        for(i=0;i<2;++i) {
            selector=i;
            fail_id=1; if(put(a+selector,v)!=v || get(a+selector)!=v)return 1;
            fail_id=2; if(indexed(a,selector,~v)!=~v || get(a+selector)!=~v)return 1;
            fail_id=3; for(j=0;j<2;++j)
                if(a[j].head!=0123456701234U || a[j].tail!=0765432107654U ||
                   a[j].r.before!=0100+j || a[j].r.after!=0200+j ||
                   a[j].r.word!=(j<=i?~v:0))return 1;
        }
        fail_id=4;if(param(a[0],v)!=v || a[0].r.word!=~v)return 1;
    }
    fail_id=0;return 0;
}
