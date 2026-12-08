/* Scalar size(6/7/8) loads must not assume a nine-bit precision.
 * Separate noinline stores intentionally leave dirty padding bits.
 * Compare to independent word masks and two's-complement references.
 */
#define NI __attribute__((noinline))
unsigned int fail_id;

#define TYPES(n) \
typedef unsigned int U##n __attribute__((size(n))); \
typedef signed int S##n __attribute__((size(n))); \
static U##n u##n; static S##n s##n; \
static volatile U##n vu##n; static volatile S##n vs##n; \
static unsigned int NI load_u##n(void){return u##n;} \
static int NI load_s##n(void){return s##n;} \
static unsigned int NI load_vu##n(void){return vu##n;} \
static int NI load_vs##n(void){return vs##n;} \
static void NI store_u##n(unsigned int v){u##n=(U##n)v;} \
static void NI store_s##n(int v){s##n=(S##n)v;} \
static void NI store_vu##n(unsigned int v){vu##n=(U##n)v;} \
static void NI store_vs##n(int v){vs##n=(S##n)v;}

TYPES(6)
TYPES(7)
TYPES(8)
TYPES(9)

#define CHECK(n) do { \
    unsigned int mask=(1U<<(n))-1U; \
    unsigned int expect_u=v&mask; \
    unsigned int expect_s=(expect_u^(1U<<((n)-1)))-(1U<<((n)-1)); \
    store_u##n(v); store_s##n((int)v); \
    store_vu##n(v); store_vs##n((int)v); \
    ++fail_id; if(load_u##n()!=expect_u)return 1; \
    ++fail_id; if((unsigned int)load_s##n()!=expect_s)return 1; \
    ++fail_id; if(load_vu##n()!=expect_u)return 1; \
    ++fail_id; if((unsigned int)load_vs##n()!=expect_s)return 1; \
} while(0)

int main(void)
{
    static const unsigned int values[]={
        0,1,037,040,077,0100,0177,0200,0377,0400,0777,01000,
        0123456701234U,0777777777777U,0400000000000U
    };
    unsigned int i,v;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i){
        v=values[i];
        CHECK(6); CHECK(7); CHECK(8); CHECK(9);
    }
    fail_id=0;
    return 0;
}
