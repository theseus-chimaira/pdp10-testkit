/* Word-addressed packed fields spanning a section boundary.
 * The host supplies and checks the physical words independently. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
#define ACCESS(N, P) \
struct r##N { unsigned before:P; unsigned word; unsigned after:36-P; } \
    __attribute__((packed)); \
union u##N { struct r##N r; unsigned raw[2]; }; \
static unsigned NI load##N(volatile union u##N *p) { return p->r.word; } \
static unsigned NI store##N(volatile union u##N *p, unsigned v) \
{ return p->r.word=v; } \
static int NI check##N(unsigned address, unsigned initial, unsigned next) \
{ \
    volatile union u##N *p=(volatile union u##N *)address; \
    fail_id=N*10+1; if(load##N(p)!=initial)return 1; \
    fail_id=N*10+2; if(store##N(p,next)!=next)return 1; \
    fail_id=N*10+3; if(load##N(p)!=next)return 1; \
    return 0; \
}
ACCESS(1,9)
ACCESS(2,18)
ACCESS(3,27)
int main(void)
{
    if(check1(05777777U,0321076543210U,0112233445566U))return 1;
    if(check2(06777777U,0321076543210U,0223344556677U))return 1;
    if(check3(07777777U,0321076543210U,0334455667700U))return 1;
    fail_id=0;return 0;
}
