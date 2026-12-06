/* A volatile packed assignment returns its stored value without rereading
 * the object.  Exercise full-width and signed/unsigned subword fields. */
#define NI __attribute__((noinline))
struct rec {
    unsigned before:9;
    unsigned word;
    signed int signed7:7;
    unsigned unsigned8:8;
    unsigned after:9;
} __attribute__((packed));
static volatile struct rec record;
volatile unsigned fail_id, input;

static unsigned NI putword(unsigned v) { return record.word=v; }
static int NI putsigned(int v) { return record.signed7=v; }
static unsigned NI putunsigned(unsigned v) { return record.unsigned8=v; }
static unsigned NI putlocal(unsigned v)
{
    volatile struct rec r;
    r.before=0123; r.after=0456; r.signed7=-7; r.unsigned8=0312;
    if((r.word=v)!=v || r.word!=v || r.before!=0123 ||
       r.after!=0456 || r.signed7!=-7 || r.unsigned8!=0312)
        return 1;
    return 0;
}

int main(void)
{
    static const unsigned values[]={0,1,077,0100,0177,0200,0377,
        0400,0777,01000,0123456701234U,0777777777777U};
    unsigned i,v,low;
    int sign;
    record.before=0123; record.after=0456;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];v=input;low=v&0177;
        sign=(int)(low&0100 ? low|~0177U : low);
        fail_id=1; if(putword(v)!=v || record.word!=v)return 1;
        fail_id=2; if(putsigned((int)v)!=sign || record.signed7!=sign)return 1;
        fail_id=3; if(putunsigned(v)!=(v&0377) || record.unsigned8!=(v&0377))return 1;
        fail_id=4; if(record.before!=0123 || record.after!=0456 || record.word!=v)return 1;
        fail_id=5; if(putlocal(v))return 1;
    }
    fail_id=0;return 0;
}
