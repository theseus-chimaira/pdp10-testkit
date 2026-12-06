/* Dynamic subobjects in a memory-resident by-value packed record. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;
struct cell {
    unsigned before:9;
    unsigned word;
    unsigned after:9;
} __attribute__((packed));
struct box {
    unsigned head:9;
    struct cell a[3];
    unsigned tail:9;
} __attribute__((packed));

static unsigned NI update(struct box b,unsigned i,unsigned v)
{
    unsigned j;
    fail_id=1;
    if((b.a[i].word=v)!=v)return ~v;
    fail_id=2;
    if(b.head!=0123 || b.tail!=0456)return ~v;
    fail_id=3;
    for(j=0;j<3;++j) {
        if(b.a[j].before!=0100+j || b.a[j].after!=0200+j ||
           b.a[j].word!=(i==j?v:j+1))return ~v;
    }
    return b.a[i].word;
}

static unsigned NI vupdate(volatile struct box b,unsigned i,unsigned v)
{
    unsigned j,n=i;
    fail_id=4;
    if((b.a[n++].word=v)!=v || n!=i+1)return ~v;
    fail_id=5;
    if(b.head!=0123 || b.tail!=0456)return ~v;
    fail_id=6;
    for(j=0;j<3;++j) {
        if(b.a[j].before!=0100+j || b.a[j].after!=0200+j ||
           b.a[j].word!=(i==j?v:j+1))return ~v;
    }
    return b.a[i].word;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    struct box b;
    unsigned i,j,k,v;
    b.head=0123;b.tail=0456;
    for(j=0;j<3;++j) {
        b.a[j].before=0100+j;b.a[j].after=0200+j;b.a[j].word=j+1;
    }
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k];v=input;
        for(i=0;i<3;++i) {
            selector=i;
            if(update(b,selector,v)!=v || vupdate(b,selector,v)!=v)return 1;
            fail_id=7;
            for(j=0;j<3;++j)
                if(b.a[j].word!=j+1 || b.a[j].before!=0100+j ||
                   b.a[j].after!=0200+j)return 1;
        }
    }
    fail_id=0;return 0;
}
