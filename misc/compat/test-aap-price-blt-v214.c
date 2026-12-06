/* Exact emitted BLT AC/X shapes. Model the copy in increasing address
 * order, not as memmove. Preserve guard cells and check the number of
 * completed transfer iterations. The architectural final AC value is
 * unspecified and is not asserted. */
#include <stdint.h>
static void blt_observe(const char *, uint64_t);
#define PRICE_PULSE_HOOK blt_observe
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int iterations;

static void blt_observe(const char *name, uint64_t ticks)
{
    (void)ticks;
    if (!strcmp(name, "it0") && !fetches) iterations = 0;
    if (!strcmp(name, "blt_t5a")) ++iterations;
}

static unsigned int addresses[216], used;
static word before[216], after[216];

static unsigned int slot(unsigned int addr)
{
    unsigned int i;
    assert(addr < 040000 && addr != ENTRY && addr != ENTRY+1);
    for (i = 0; i < used; ++i)
        if (addresses[i] == addr) return i;
    assert(used < sizeof addresses/sizeof addresses[0]);
    addresses[used] = addr;
    before[used] = after[used] = (0123456701234ULL ^ ((word)addr * 010101010101ULL)) & FW;
    return used++;
}

int threadmain(int argc, char **argv)
{
    unsigned int key, ac, x, y, src, dst, n, end, i, j, k;
    unsigned long long xv;
    int got;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %u %u %o %o %o %u %o %llo", &key,&ac,&x,&y,&src,&dst,&n,&end,&xv)) == 9) {
        assert(ac < 16 && x < 16 && (!x || x != ac));
        assert(n && n <= 100 && dst+n-1 == end);
        assert(((y+(x?xv:0))&RT) == end);
        assert(src+n <= 040000 && dst+n <= 040000);
        used = 0;
        for (i = 0; i < n; ++i) { slot(src+i); slot(dst+i); }
        /* Guard cells adjacent to both ranges, unless code or outside memory. */
        if (src && src-1 != ENTRY && src-1 != ENTRY+1) slot(src-1);
        if (dst && dst-1 != ENTRY && dst-1 != ENTRY+1) slot(dst-1);
        if (src+n < 040000 && src+n != ENTRY && src+n != ENTRY+1) slot(src+n);
        if (dst+n < 040000 && dst+n != ENTRY && dst+n != ENTRY+1) slot(dst+n);
        i=slot(ac); before[i]=after[i]=((word)src<<18)|dst;
        if (x) { i=slot(x); before[i]=after[i]=xv; }
        for (i = 0; i < n; ++i) {
            j=slot(src+i); k=slot(dst+i); after[k]=after[j];
        }
        for (i = 0; i < used; ++i)
            cell(addresses[i],before[i],after[i],addresses[i]==ac?0:FW);
        probe("blt-v214",0251,ac,x,0,y,ENTRY+1,key);
        if (iterations != n) {
            fprintf(stderr,"BLT key %u: %u iterations, expected %u\n",key,iterations,n);
            return 1;
        }
    }
    return got != EOF || ferror(stdin);
}
