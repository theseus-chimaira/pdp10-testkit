/* Constant packed exact32 pointer plus a signed runtime displacement.
   This also checks the adjacent exact16 array's native representation. */
typedef unsigned u16 __attribute__((size(16)));
typedef unsigned u32 __attribute__((size(32)));
struct rec { unsigned char pad; u16 a[8]; u32 b[8]; } __attribute__((packed));
static struct rec x;
volatile int n;
volatile unsigned fail_id;

static __attribute__((noinline)) u16 *f16(int i) { return &x.a[4]+i; }
static __attribute__((noinline)) u32 *f32(int i) { return &x.b[4]+i; }
static __attribute__((noinline)) u16 *g16(int i) { return &x.a[i]; }
static __attribute__((noinline)) u32 *g32(int i) { return &x.b[i]; }

int main(void)
{
    n=-2;
    fail_id=1; if(f16(n)!=&x.a[2])return 1;
    fail_id=2; if(f32(n)!=&x.b[2])return 2;
    n=2;
    fail_id=3; if(g16(n)!=&x.a[2])return 3;
    fail_id=4; if(g32(n)!=&x.b[2])return 4;
    fail_id=0; return 0;
}
