/* Test the actual hidden-result ABI with overlapping word ranges.
   Raw symbol declarations pass the result and source addresses in
   AC1 and AC2; the C frontend cannot insert an intermediate result. */
volatile int __test_exit, fail_id;

struct s5 { unsigned w[5]; };
struct s6 { unsigned w[6]; };
struct s7 { unsigned w[7]; };

struct s5 __attribute__((noinline)) ret5_v19(struct s5 *p) { return *p; }
struct s6 __attribute__((noinline)) ret6_v19(struct s6 *p) { return *p; }
struct s7 __attribute__((noinline)) ret7_v19(struct s7 *p) { return *p; }

extern void raw5(unsigned *,unsigned *) __asm__("ret5_v19");
extern void raw6(unsigned *,unsigned *) __asm__("ret6_v19");
extern void raw7(unsigned *,unsigned *) __asm__("ret7_v19");

static unsigned block[24];

static unsigned value(unsigned i)
{
    return 0123456701234U ^ (i * 010101010101U);
}

static int __attribute__((noinline)) check(unsigned n,unsigned src,unsigned dst)
{
    unsigned i,expected;
    for(i=0;i<24;++i) block[i]=value(i);
    if(n==5) raw5(block+dst,block+src);
    else if(n==6) raw6(block+dst,block+src);
    else raw7(block+dst,block+src);
    for(i=0;i<24;++i) {
        expected=value(i>=dst && i<dst+n ? src+i-dst : i);
        if(block[i]!=expected) return 0;
    }
    return 1;
}

int main(void)
{
    unsigned n,d;
    static struct s5 a={{1,2,3,4,5}}, b;
    fail_id=0;
    b=ret5_v19(&a);
    for(d=0;d<5;++d) if(b.w[d]!=d+1) {fail_id=1;return 1;}
    for(n=5;n<=7;++n)
        for(d=0;d<=2*n;++d)
            if(!check(n,8,d+8-n)) {fail_id=100*n+d;return 1;}
    return 0;
}
