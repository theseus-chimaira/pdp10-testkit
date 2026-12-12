/* Native byte loads and two-slot pointer adjustments.  Test all value
 * bits, neighboring elements and both signs of the displacement. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, pattern;
volatile int index_v972;
typedef unsigned int U16 __attribute__((size(16)));
typedef signed int S16 __attribute__((size(16)));
#define PROBE(U,S,N) \
static volatile U a##N[8]; \
static volatile S b##N[8]; \
static unsigned NI load_u##N(int i) { return a##N[i]; } \
static int NI load_s##N(int i) { return b##N[i]; } \
static unsigned NI from_u##N(const volatile U *p,int i) { return *(p+i); } \
static int NI from_s##N(const volatile S *p,int i) { return *(p+i); } \
static unsigned NI test##N(unsigned x) { \
    int i,j; unsigned y,z,mask=(1U<<N)-1,sign=1U<<(N-1); \
    for(i=0;i<8;i++){ y=(x^(01234567U*i))&mask; a##N[i]=(U)y; b##N[i]=(S)y; } \
    for(i=0;i<8;i++){ y=(x^(01234567U*i))&mask; z=(y^sign)-sign; index_v972=i; \
        if(load_u##N(index_v972)!=y || (unsigned)load_s##N(index_v972)!=z)return 1; \
        for(j=0;j<2;j++){ index_v972=i-(3+j); \
            if(from_u##N(&a##N[3+j],index_v972)!=y || (unsigned)from_s##N(&b##N[3+j],index_v972)!=z)return 2; } } \
    return 0; }
typedef unsigned char U9;
typedef signed char S9;
typedef unsigned short U18;
typedef signed short S18;
PROBE(U9,S9,9)
PROBE(U16,S16,16)
PROBE(U18,S18,18)
int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,077777,0100000,0177777,0400000,0777777,0777777777777U};
    unsigned i;
    for(i=0;i<sizeof(values)/sizeof(values[0]);i++){
        pattern=values[i];
        fail_id=9; if(test9(pattern))return 9;
        fail_id=16; if(test16(pattern))return 16;
        fail_id=18; if(test18(pattern))return 18;
    }
    fail_id=0; return 0;
}
