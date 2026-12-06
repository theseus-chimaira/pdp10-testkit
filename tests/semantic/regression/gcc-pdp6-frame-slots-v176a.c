/* A frame location can hold either a scalar or an encoded byte pointer.
 * Keep actual byte selections observable across calls and stack spills. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector, input;
#define TEST(T,N,M,S,B) \
struct rec_##N { unsigned first; T a[8]; unsigned last; }; \
static T NI read_##N(volatile T *p) { return *p; } \
static void NI write_##N(volatile T *p,unsigned v) { *p=v; } \
static int NI check_##N(unsigned v,unsigned i) { \
    volatile struct rec_##N r; volatile T local; \
    volatile T *volatile saved; unsigned j; \
    unsigned low=v&(M); int e=(S)&&(low&(S))?(int)(low|~(M)):(int)low; \
    r.first=0123456701234U;r.last=0765432107654U; \
    for(j=0;j<8;++j)r.a[j]=j+1; \
    local=0;saved=&local;write_##N(saved,v); \
    fail_id=(B)+1;if(read_##N(saved)!=e||local!=e)return 1; \
    saved=&r.a[i];write_##N(saved,v); \
    fail_id=(B)+2;if(read_##N(saved)!=e||r.a[i]!=e)return 1; \
    fail_id=(B)+3;for(j=0;j<8;++j)if(r.a[j]!=(j==i?e:(int)j+1))return 1; \
    fail_id=(B)+4;if(r.first!=0123456701234U||r.last!=0765432107654U||local!=e)return 1; \
    return 0; \
}
TEST(unsigned char,uc,0777U,0U,10)
TEST(signed char,sc,0777U,0400U,20)
TEST(unsigned short,uh,0777777U,0U,30)
TEST(short,sh,0777777U,0400000U,40)
int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,01000,
        0377777,0400000,0777777,01000000,0777777777777U};
    unsigned i,j;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];
        for(j=0;j<8;++j) {
            selector=j;
            if(check_uc(input,selector)||check_sc(input,selector)||
               check_uh(input,selector)||check_sh(input,selector))return 1;
        }
    }
    fail_id=0;return 0;
}
