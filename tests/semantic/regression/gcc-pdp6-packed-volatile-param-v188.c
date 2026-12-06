/* A volatile by-value record already in its incoming memory home. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input;
struct rec { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));

static unsigned NI update(volatile struct rec r,unsigned v)
{
    fail_id=1;
    if((r.word=v)!=v)return ~v;
    fail_id=2;
    if(r.before!=0123 || r.after!=0456)return ~v;
    fail_id=3;
    return r.word;
}
int main(void)
{
    struct rec arg;
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned i,v;
    arg.before=0123;arg.after=0456;arg.word=0123456701234U;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];v=input;
        if(update(arg,v)!=v)return 1;
        fail_id=4;
        if(arg.before!=0123 || arg.after!=0456 ||
           arg.word!=0123456701234U)return 1;
    }
    fail_id=0;return 0;
}
