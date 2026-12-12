/* Exercise fixed packed record origins in all four native byte slots.
 * Check signed constant pointer advances, write-through, and the complete
 * neighboring payload through an independent native-byte oracle. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, input;
struct cell { unsigned before:18; unsigned word; unsigned after:9; }
    __attribute__((packed));
static volatile struct cell g[8];
static unsigned NI field(volatile unsigned char *p, unsigned pos,
                         unsigned len)
{
    unsigned r=0, i;
    for(i=0;i<len;++i,++pos)
        r=(r<<1)|((p[pos/9]>>(8-pos%9))&1);
    return r;
}
#define CASE(N) \
static unsigned NI access_##N(unsigned v) \
{ \
    volatile struct cell *p=&g[N]; \
    p->word=v; \
    p[1].word=~v; \
    p+=2; \
    p->word=v^0777U; \
    p-=1; \
    return p->word; \
}
CASE(0)
CASE(1)
CASE(2)
CASE(3)
static unsigned NI unknown(volatile struct cell *p,unsigned v)
{
    p->word=v;
    p[1].word=~v;
    p+=2;
    p->word=v^0777U;
    p-=1;
    return p->word;
}
static void NI reset(void)
{
    unsigned j;
    for(j=0;j<8;++j) {
        g[j].before=0123456+j;
        g[j].word=0123456701234U+j;
        g[j].after=0654+j;
    }
}
static int NI verify(unsigned start,unsigned v)
{
    unsigned j,w;
    volatile unsigned char *p=(volatile unsigned char *)&g[0];
    for(j=0;j<8;++j,p+=7) {
        w=0123456701234U+j;
        if(j==start)w=v;
        if(j==start+1)w=~v;
        if(j==start+2)w=v^0777U;
        if(field(p,0,18)!=0123456+j || field(p,18,36)!=w ||
           field(p,54,9)!=0654+j)return 1;
    }
    return 0;
}
int main(void)
{
    static const unsigned patterns[]={0,1,0777,0777777,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned k,v;
    fail_id=1;if(sizeof(struct cell)!=7)return 1;
    for(k=0;k<sizeof(patterns)/sizeof(patterns[0]);++k) {
        input=patterns[k];v=input;
        reset();fail_id=2;if(access_0(v)!=~v||verify(0,v))return 1;
        reset();fail_id=3;if(access_1(v)!=~v||verify(1,v))return 1;
        reset();fail_id=4;if(access_2(v)!=~v||verify(2,v))return 1;
        reset();fail_id=5;if(access_3(v)!=~v||verify(3,v))return 1;
        reset();fail_id=6;if(unknown(&g[3],v)!=~v||verify(3,v))return 1;
    }
    fail_id=0;return 0;
}
