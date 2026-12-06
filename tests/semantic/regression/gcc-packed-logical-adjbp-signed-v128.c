/* Signed runtime displacement from a constant packed logical pointer.
   The v127 raw dynamic ADJBP emitter treated negative counts as zero. */
typedef unsigned U __attribute__((size(16)));

struct record_v128 {
    unsigned tag:3;
    U a[32];
} __attribute__((packed));

static struct record_v128 r;
static volatile int n;
volatile unsigned fail_id;

static U * __attribute__((noinline))
adjust_v128(int i)
{
    return &r.a[12]+i;
}

int main(void)
{
    n=-5;
    fail_id=1;
    if (adjust_v128(n)!=&r.a[7]) return 1;
    n=5;
    fail_id=2;
    if (adjust_v128(n)!=&r.a[17]) return 2;
    n=0;
    fail_id=3;
    if (adjust_v128(n)!=&r.a[12]) return 3;
    n=-12;
    fail_id=4;
    if (adjust_v128(n)!=&r.a[0]) return 4;
    n=19;
    fail_id=5;
    if (adjust_v128(n)!=&r.a[31]) return 5;
    fail_id=0;
    return 0;
}
