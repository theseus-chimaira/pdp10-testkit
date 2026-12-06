/* Packed scalar subobjects of word-addressed enclosing aggregates. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct outer { unsigned head; struct rec r; unsigned tail; };
union overlay { struct rec r; unsigned words[2]; };
static volatile struct outer a[2];
static volatile union overlay u;
static unsigned NI putouter(unsigned i,unsigned v) { return a[i].r.word=v; }
static unsigned NI putunion(unsigned v) { return u.r.word=v; }
static unsigned NI getouter(unsigned i) { return a[i].r.word; }
static unsigned NI getunion(void) { return u.r.word; }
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
            fail_id=1; if(putouter(selector,v)!=v || getouter(selector)!=v)return 1;
            fail_id=2; for(j=0;j<2;++j)
                if(a[j].head!=0123456701234U || a[j].tail!=0765432107654U ||
                   a[j].r.before!=0100+j || a[j].r.after!=0200+j ||
                   a[j].r.word!=(j<=i?v:0))return 1;
        }
        u.r.before=0123;u.r.after=0456;u.r.word=0;
        fail_id=3;if(putunion(v)!=v || getunion()!=v)return 1;
        fail_id=4;if(u.r.before!=0123 || u.r.after!=0456)return 1;
    }
    fail_id=0;return 0;
}
