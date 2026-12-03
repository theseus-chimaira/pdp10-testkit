/* Direct symbol addresses reach the aligned builtin path.  Keep the
 * objects larger than the copy and clear to detect overrun. */
volatile int __test_exit, fail_id;
static unsigned src[8]={11,22,33,44,55,66,77,88};
static unsigned dst[8];

static void __attribute__((noinline)) copy3(void)
{ __builtin_memcpy(dst,src,3*sizeof(unsigned)); }
static void __attribute__((noinline)) clear4(void)
{ __builtin_memset(dst,0,4*sizeof(unsigned)); }

int main(void)
{
    unsigned i;
    fail_id=0;
    for(i=0;i<8;++i) dst[i]=~0U;
    copy3();
    for(i=0;i<8;++i)
        if(dst[i]!=(i<3 ? src[i] : ~0U)) { fail_id=1;return 1; }
    clear4();
    for(i=0;i<8;++i)
        if(dst[i]!=(i<4 ? 0U : ~0U)) { fail_id=2;return 1; }
    return 0;
}
