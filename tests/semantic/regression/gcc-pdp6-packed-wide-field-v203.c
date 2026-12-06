/* Dynamic packed wide bitfield. Contiguous 45-bit physical payload
 * has no native71 redundant sign bit. The enclosing row is word
 * addressed; the array stride is seven nine-bit bytes. */
__extension__ typedef unsigned long long wide;
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector;
struct cell { unsigned before:9; wide value:45; unsigned after:9; } __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
union storage { struct outer row; unsigned long raw[9]; };
static volatile union storage data;
static volatile wide input=0123456701234567ULL;
static wide NI put(unsigned i,wide v) { return data.row.a[i].value=v; }
static wide NI get(unsigned i) { return data.row.a[i].value; }
static wide NI indirect(volatile struct outer *p,unsigned i,wide v) { return p->a[i].value=v; }

static void insert(unsigned long *w,unsigned pos,unsigned width,unsigned long value)
{
    unsigned b;
    for(b=0;b<width;++b) {
        unsigned n=pos+b;
        unsigned long mask=1UL<<(35-n%36);
        if((value>>(width-1-b))&1UL)w[n/36]|=mask;
        else w[n/36]&=~mask;
    }
}

int main(void)
{
    unsigned i,j;
    unsigned long w[9];
    wide v=input;
    fail_id=1;
    if(sizeof(struct cell)!=7 || sizeof(struct outer)!=36)return 1;
    for(i=0;i<4;++i) {
        selector=i;
        for(j=0;j<9;++j)data.raw[j]=w[j]=0123456701234UL+j;
        insert(w,45+63*i,9,0123UL);
        insert(w,54+63*i,36,0456701234567UL);
        fail_id=2;
        if(put(selector,v)!=v)return 1;
        fail_id=3;
        for(j=0;j<9;++j)if(data.raw[j]!=w[j])return 1;
        fail_id=4;
        if(get(selector)!=v)return 1;
        fail_id=5;
        if(indirect(&data.row,selector,v)!=v)return 1;
        for(j=0;j<9;++j)if(data.raw[j]!=w[j])return 1;
    }
    fail_id=0;return 0;
}
