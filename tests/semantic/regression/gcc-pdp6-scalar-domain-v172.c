/* Standalone scalar loads and stores versus packed storage.
 * Expected signed values are calculated from physical low bits,
 * without relying on the narrowing operation under test. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned input;
static volatile unsigned index_value;
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return 1; } while (0)

#define TEST(T,N,MASK,SIGN,BASE) \
static volatile T scalar_##N; \
static volatile T array_##N[8]; \
struct rec_##N { unsigned before; T member; T a[8]; unsigned after; }; \
static volatile struct rec_##N rec_##N; \
static volatile T *volatile ptr_##N; \
static int NI expected_##N(unsigned x) { \
    unsigned v=x & (MASK); \
    return (SIGN) && (v & (SIGN)) ? (int)(v | ~(MASK)) : (int)v; \
} \
static void NI scalar_store_##N(unsigned x) { scalar_##N=x; } \
static int NI scalar_load_##N(void) { return scalar_##N; } \
static void NI ptr_store_##N(volatile T *p,unsigned x) { *p=x; } \
static int NI ptr_load_##N(volatile T *p) { return *p; } \
static void NI index_store_##N(unsigned i,unsigned x) { array_##N[i]=x; } \
static int NI index_load_##N(unsigned i) { return array_##N[i]; } \
static void NI member_store_##N(volatile struct rec_##N *p,unsigned i,unsigned x) { \
    p->member=x; p->a[i]=x; \
} \
static int NI local_##N(unsigned x,unsigned i) { \
    volatile T local=0, a[8]; unsigned j; int e=expected_##N(x); \
    for(j=0;j<8;++j) a[j]=j+1; \
    ptr_store_##N(&local,x); \
    ptr_##N=&a[i]; ptr_store_##N(ptr_##N,x); \
    if(local!=e || ptr_load_##N(&local)!=e || ptr_load_##N(ptr_##N)!=e) return 1; \
    for(j=0;j<8;++j) if(a[j]!=(j==i?e:(int)j+1)) return 2; \
    ptr_##N=0; return 0; \
} \
static int NI check_##N(unsigned x,unsigned i) { \
    unsigned j; int e=expected_##N(x); \
    CHECK(BASE+1,(scalar_store_##N(x),scalar_load_##N()==e)); \
    ptr_##N=&scalar_##N; ptr_store_##N(ptr_##N,x^3U); \
    CHECK(BASE+2,scalar_load_##N()==expected_##N(x^3U)); \
    for(j=0;j<8;++j) { array_##N[j]=j+1; rec_##N.a[j]=j+1; } \
    rec_##N.before=0123456701234U;rec_##N.after=0765432107654U; \
    index_store_##N(i,x);member_store_##N(&rec_##N,i,x); \
    CHECK(BASE+3,index_load_##N(i)==e && rec_##N.member==e); \
    for(j=0;j<8;++j) { \
        CHECK(BASE+4,array_##N[j]==(j==i?e:(int)j+1)); \
        CHECK(BASE+5,rec_##N.a[j]==(j==i?e:(int)j+1)); \
    } \
    CHECK(BASE+6,rec_##N.before==0123456701234U && rec_##N.after==0765432107654U); \
    CHECK(BASE+7,local_##N(x,i)==0); \
    return 0; \
}
TEST(unsigned char,uc,0777U,0U,10)
TEST(signed char,sc,0777U,0400U,20)
TEST(unsigned short,uh,0777777U,0U,30)
TEST(short,sh,0777777U,0400000U,40)

static volatile unsigned full_word;
static void NI store_full_q(unsigned x) { full_word=(unsigned char)x; }
static void NI store_full_h(unsigned x) { full_word=(unsigned short)x; }
static void NI store_full(unsigned x) { full_word=x; }

int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,01000,
        0377777,0400000,0777777,01000000,0123456701234U,0777777777777U};
    unsigned i,j,x;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i]; x=input;
        for(j=0;j<8;++j) {
            index_value=j;
            if(check_uc(x,index_value)||check_sc(x,index_value)||
               check_uh(x,index_value)||check_sh(x,index_value)) return 1;
        }
        store_full(~0U);store_full_q(x);
        CHECK(51,full_word==(x&0777U));
        store_full(~0U);store_full_h(x);
        CHECK(52,full_word==(x&0777777U));
        store_full(x);CHECK(53,full_word==x);
    }
    fail_id=0; return 0;
}
