/* Measure actual consecutive IT0 intervals. Reuse the Type 166 trace
 * harness, with private core banks and an optional interleaved pair.
 * Do not reset the memory-cycle state between guest instructions.
 */
#include <stdint.h>
static void sequence_pulse_v578(const char *, uint64_t);
#define PRICE_PULSE_HOOK sequence_pulse_v578
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_PULSE_HOOK
#undef PRICE_OPERANDS_NO_MAIN

static unsigned int begin_v578, end_v578, key_v578, last_pc_v578;
static unsigned int stopped_v578, limit_v578;
static uint64_t last_clock_v578;

static void sequence_pulse_v578(const char *name, uint64_t ticks)
{
    unsigned int pc;
    if (strcmp(name, "it0")) return;
    pc = current->pc;
    if (fetches) {
        printf("I %u %u %06o %06o %llu\n", key_v578, fetches-1,
               last_pc_v578, pc, (unsigned long long)(ticks-last_clock_v578));
    }
    last_pc_v578 = pc;
    last_clock_v578 = ticks;
    if (pc < begin_v578 || pc >= end_v578 || fetches >= limit_v578)
        stopped_v578 = 1;
}

static void freecore_v578(Mem *m)
{
    CMem *c = m->module;
    free(c->filename); free(c->core); free(c); free(m);
}

int threadmain(int argc, char **argv)
{
    unsigned int banks, interleaved, n, j, addr, k, i;
    unsigned int addrs[256];
    word values[256];
    unsigned long long value;
    int got;
    (void)argc; (void)argv; debugfp = stderr;
    while ((got = scanf("%u %u %u %o %o %u %u", &key_v578, &banks,
                        &interleaved, &begin_v578, &end_v578,
                        &limit_v578, &n)) == 7) {
        Apr *apr = (Apr *)makeapr(0, NULL);
        Mem *core[2], *fast = makefastmem(0);
        assert((banks == 1 || banks == 2) && interleaved <= 1);
        assert(n <= sizeof addrs / sizeof addrs[0]);
        for (i = 0; i < banks; ++i) {
            core[i] = makecoremem("/dev/null", 040000);
            core[i]->poweron(core[i]);
            attachmem(core[i], 0, &apr->membus, i);
        }
        if (interleaved) assert(interleavemem(&apr->membus, 1));
        fast->poweron(fast); attachmem(fast, 0, &apr->membus, -1);
        rtcchan = chancreate(sizeof(RtcMsg), 20);
        apr_set_power(apr, 1); aprcycle(apr);
        for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
        assert(!apr->pulse);
        for (j = 0; j < n; ++j) {
            assert(scanf("%o %llo", &addr, &value) == 2);
            assert(addr < banks*040000 && value <= FW);
            for (k = 0; k < j; ++k) assert(addrs[k] != addr);
            addrs[j] = addr; values[j] = value;
            *getmemref(&apr->membus, addr, 1, NULL) = value;
        }
        fetches = 0; stopped_v578 = 0; current = apr;
        apr->pc = begin_v578; apr->run = 1; pulse(apr, &it0, 1);
        for (i = 0; i < 2000000 && !stopped_v578 && apr->pulse; ++i)
            aprcycle(apr);
        current = NULL;
        printf("R %u %06o %u", key_v578, last_pc_v578, fetches);
        for (j = 0; j < n; ++j)
            printf(" %012llo", (unsigned long long)*getmemref(&apr->membus, addrs[j], 1, NULL));
        printf("\nDONE %u %u\n", key_v578, stopped_v578);
        chanfree(apr->clkchan); chanfree(apr->rptchan); chanfree(rtcchan);
        for (i = 0; i < banks; ++i) freecore_v578(core[i]);
        free(fast->module); free(fast); free(apr);
    }
    return got != EOF || ferror(stdin);
}
