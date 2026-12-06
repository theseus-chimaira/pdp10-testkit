/* Check named volatile packed arrays at constant and dynamic positions.
 * Each element has a crossing full word and independent guard fields. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
static volatile struct rec a[4];
static unsigned NI put0(unsigned v) { return a[0].word=v; }
static unsigned NI put1(unsigned v) { return a[1].word=v; }
static unsigned NI put(unsigned i,unsigned v) { return a[i].word=v; }
static unsigned NI get(unsigned i) { return a[i].word; }
static unsigned NI post(unsigned *i,unsigned v) { return a[(*i)++].word=v; }
static unsigned NI param(volatile struct rec r,unsigned v)
{
    r.word=v;
    if(r.before!=0123 || r.after!=0456)return ~v;
    return r.word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    struct rec arg;
    unsigned i,j,k,v,n;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];v=input;
        for(j=0;j<4;++j) {
            selector=j;
            a[j].before=0100+j; a[j].after=0200+j;
            a[j].word=0;
        }
        fail_id=1; if(put0(v)!=v || a[0].word!=v)return 1;
        fail_id=2; if(put1(~v)!=~v || a[1].word!=~v)return 1;
        fail_id=3; if(a[0].word!=v || a[2].word!=0 || a[3].word!=0)return 1;
        for(j=0;j<4;++j) {
            selector=j;
            fail_id=4;if(put(selector,v)!=v || get(selector)!=v)return 1;
            fail_id=5;for(k=0;k<4;++k)
                if(a[k].before!=0100+k || a[k].after!=0200+k)return 1;
        }
        for(j=0;j<4;++j) {
            n=j;fail_id=6;if(post(&n,~v)!=~v || n!=j+1 || get(j)!=~v)return 1;
        }
        fail_id=7;for(k=0;k<4;++k)
            if(a[k].before!=0100+k || a[k].after!=0200+k || a[k].word!=~v)return 1;
        arg.before=0123;arg.after=0456;arg.word=0;
        fail_id=8;if(param(arg,v)!=v)return 1;
    }
    fail_id=0;return 0;
}
