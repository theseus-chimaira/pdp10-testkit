/* Native and logical exact16 pointers have the same source-language
 * pointer type.  Eliminate a selector test only when the RTL proves
 * its representation; keep the unknown, merged and reloaded cases. */
#define NI __attribute__((noinline))
typedef unsigned u16 __attribute__((size(16)));
struct packed16 { unsigned before:3; u16 a[4]; unsigned after:5; }
    __attribute__((packed));
static volatile struct packed16 g;
static volatile u16 a[4];
static volatile unsigned short h[4];
static volatile u16 *volatile saved;
volatile unsigned fail_id, __test_exit, input, select_value;

static unsigned NI native_local(unsigned x)
{
    unsigned short s=0;
    volatile unsigned short *p=&s;
    *p=x;
    return s;
}
static int NI signed_local(unsigned x)
{
    short s=0;
    volatile short *p=&s;
    *p=(short)x;
    return s;
}
static unsigned NI exact_local(unsigned x)
{
    u16 s=0;
    volatile u16 *p=&s;
    *p=(u16)x;
    return s;
}
static void NI unknown(volatile u16 *p,unsigned v)
{
    *p=(u16)v;
}
static void NI merged(unsigned which,unsigned v)
{
    volatile u16 *p;
    if(which) p=&g.a[1]; else p=&a[1];
    *p=(u16)v;
}
static void NI reloaded(unsigned v)
{
    volatile u16 *p=saved;
    *p=(u16)v;
}
static unsigned NI half_array(unsigned x)
{
    volatile unsigned short *p=&h[1];
    *p=x;
    return h[1];
}
int main(void)
{
    static const unsigned patterns[]={0,1,037777,040000,077777,0100000,
        0177777,0377777,0400000,0777777,0777777777777U};
    unsigned i,j,v,low;
    int expect;
    for(i=0;i<sizeof(patterns)/sizeof(patterns[0]);++i) {
        input=patterns[i]; v=input; low=v&0777777;
        expect=(int)low; if(low&0400000) expect-=01000000;
        fail_id=1; if(native_local(v)!=low || signed_local(v)!=expect ||
                        exact_local(v)!=(v&0177777))return 1;
        for(j=0;j<4;++j) { a[j]=010+j; g.a[j]=020+j; h[j]=030+j; }
        g.before=5;g.after=027;
        fail_id=2; if(half_array(v)!=low || h[0]!=030 || h[2]!=032 || h[3]!=033)return 1;
        unknown(&a[2],v); unknown(&g.a[2],v);
        fail_id=3; if(a[2]!=(v&0177777)||g.a[2]!=(v&0177777))return 1;
        select_value=0; merged(select_value,v);
        select_value=1; merged(select_value,v);
        fail_id=4; if(a[1]!=(v&0177777)||g.a[1]!=(v&0177777))return 1;
        saved=&a[3]; reloaded(v); saved=&g.a[3]; reloaded(v);
        fail_id=5; if(a[3]!=(v&0177777)||g.a[3]!=(v&0177777))return 1;
        fail_id=6; if(a[0]!=010||g.a[0]!=020||g.before!=5||g.after!=027)return 1;
    }
    fail_id=0;return 0;
}
