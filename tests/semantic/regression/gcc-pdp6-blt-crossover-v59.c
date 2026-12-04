/* Task E: constant word-count builtin transfers and fills, both direct
 * and register-based. Adjacent words and unchanged source are checked.
 * Do not substitute libc calls for the target aligned builtin path.
 */
typedef unsigned long W;
#define NI __attribute__((noinline))
W src[10], dst[10];
volatile unsigned fail_id;
#define DEFINE(N) \
void NI copy_direct_##N(void) { __builtin_memcpy(dst,src,N*sizeof(W)); } \
void NI copy_indexed_##N(W *d,const W *s) { __builtin_memcpy(d,s,N*sizeof(W)); } \
void NI zero_direct_##N(void) { __builtin_memset(dst,0,N*sizeof(W)); } \
void NI zero_indexed_##N(W *d) { __builtin_memset(d,0,N*sizeof(W)); } \
void NI fill_direct_##N(void) { __builtin_memset(dst,0123,N*sizeof(W)); } \
void NI fill_indexed_##N(W *d) { __builtin_memset(d,0123,N*sizeof(W)); }
DEFINE(1)
DEFINE(2)
DEFINE(3)
DEFINE(4)
DEFINE(5)
DEFINE(6)
DEFINE(7)
DEFINE(8)

static void NI reset(void)
{
    unsigned i;
    for (i=0;i<10;++i) {
        src[i] = 012345670123UL + i * 01234567UL;
        dst[i] = 0777777777777UL;
    }
}

static int NI check(unsigned n,unsigned off,unsigned mode)
{
    unsigned i;
    W v, s;
    for (i=0;i<10;++i) {
        s=012345670123UL+i*01234567UL;
        v=0777777777777UL;
        if (i>=off && i<off+n)
            v=mode==0?s:mode==1?0:0123123123123UL;
        if (src[i]!=s || dst[i]!=v) return 0;
    }
    return 1;
}

#define TEST(N) \
    fail_id=(N)*10+1; reset(); copy_direct_##N(); if (!check(N,0,0)) return 1; \
    fail_id=(N)*10+2; reset(); copy_indexed_##N(dst+1,src+1); if (!check(N,1,0)) return 2; \
    fail_id=(N)*10+3; reset(); zero_direct_##N(); if (!check(N,0,1)) return 3; \
    fail_id=(N)*10+4; reset(); zero_indexed_##N(dst+1); if (!check(N,1,1)) return 4; \
    fail_id=(N)*10+5; reset(); fill_direct_##N(); if (!check(N,0,2)) return 5; \
    fail_id=(N)*10+6; reset(); fill_indexed_##N(dst+1); if (!check(N,1,2)) return 6;

int main(void)
{
    TEST(1)
    TEST(2)
    TEST(3)
    TEST(4)
    TEST(5)
    TEST(6)
    TEST(7)
    TEST(8)
    fail_id=0;
    return 0;
}
