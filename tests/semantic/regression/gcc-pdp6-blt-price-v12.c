/* Constant, word-aligned copies and fills around the BLT threshold.
 * Verify the surrounding words and the C-byte tail independently. */
volatile int __test_exit, fail_id;
static unsigned src[8]={11,22,33,44,55,66,77,88};
static unsigned dst[8];

static void __attribute__((noinline)) copy3(void)
{ __builtin_memcpy(dst+1,src+1,3*sizeof(unsigned)); }
static void __attribute__((noinline)) copy4(void)
{ __builtin_memcpy(dst+1,src+1,4*sizeof(unsigned)); }
static void __attribute__((noinline)) clear4(void)
{ __builtin_memset(dst+1,0,4*sizeof(unsigned)); }
static void __attribute__((noinline)) clear4ptr(unsigned *p)
{ __builtin_memset(p,0,4*sizeof(unsigned)); }
static void __attribute__((noinline)) clear5(void)
{ __builtin_memset(dst+1,0,5*sizeof(unsigned)); }
static void __attribute__((noinline)) fill4(void)
{ __builtin_memset(dst+1,3,4*sizeof(unsigned)); }
static void __attribute__((noinline)) clear1(void)
{ __builtin_memset(dst+1,0,sizeof(unsigned)); }
static void __attribute__((noinline)) clear_tail(void)
{ __builtin_memset(dst+1,0,4*sizeof(unsigned)+1); }

static void reset(void)
{
    unsigned i;
    for (i=0;i<8;++i) dst[i]=~0U;
}
static int check(unsigned n,unsigned value)
{
    unsigned i;
    for (i=0;i<8;++i)
        if (dst[i]!=(i>0 && i<=n ? value : ~0U)) return 0;
    return 1;
}
int main(void)
{
    unsigned i;
    fail_id=0;
    reset();copy3();
    for(i=0;i<8;++i)
        if(dst[i]!=(i>0 && i<=3 ? src[i] : ~0U)) { fail_id=1;return 1; }
    reset();copy4();
    for(i=0;i<8;++i)
        if(dst[i]!=(i>0 && i<=4 ? src[i] : ~0U)) { fail_id=2;return 1; }
    reset();clear4();if(!check(4,0)) { fail_id=3;return 1; }
    reset();clear4ptr(dst+1);if(!check(4,0)) { fail_id=4;return 1; }
    reset();clear5();if(!check(5,0)) { fail_id=5;return 1; }
    reset();fill4();if(!check(4,0003003003003U)) { fail_id=6;return 1; }
    reset();clear1();if(!check(1,0)) { fail_id=7;return 1; }
    reset();clear_tail();
    for(i=0;i<8;++i)
        if(dst[i]!=(i>0 && i<=4 ? 0U : i==5 ? 0000777777777U : ~0U))
            { fail_id=8;return 1; }
    return 0;
}
