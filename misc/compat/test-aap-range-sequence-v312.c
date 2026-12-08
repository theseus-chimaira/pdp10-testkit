/* Observe complete emitted unsigned range sequences, stopping at
 * the first instruction outside the sequence. Two private 16K core
 * modules, fast ACs, no interrupts or interleaving. */
#include <stdint.h>
static void range_pulse(const char *, uint64_t);
#define PRICE_PULSE_HOOK range_pulse
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

#define RANGE_DATA 040000
#define MAX_WORDS 32
static unsigned int key_now, requests, stop0, stop1, stopped;
static unsigned int pcs[16];
static uint64_t clocks[16];

static void range_pulse(const char *name, uint64_t ticks)
{
    unsigned int addr, fast;
    if (!strcmp(name, "it0")) {
        assert(fetches < 16);
        pcs[fetches] = current->pc;
        clocks[fetches] = ticks;
        if (current->pc == stop0 || current->pc == stop1)
            stopped = 1;
    }
    if (!fetches || stopped || strcmp(name, "mc_rq_1")) return;
    addr = ((unsigned int)current->rla << 10) | (current->ma & 01777);
    fast = !!(current->membus.c12 & MEMBUS_MA_FMC_SEL1);
    printf("REQ %u %u %u %06o %u %u %u\n", key_now, requests++,
           fetches-1, addr, fast, (unsigned int)current->mc_rd,
           (unsigned int)current->mc_wr);
}

static void probe_range(unsigned int key, unsigned int n,
                        word *image, word *regs, word data)
{
    Apr *apr = (Apr *)makeapr(0, NULL);
    Mem *core = makecoremem("/dev/null", 040000);
    Mem *other = makecoremem("/dev/null", 040000);
    Mem *fast = makefastmem(0);
    unsigned int i;
    core->poweron(core); other->poweron(other); fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(other, 0, &apr->membus, 1);
    attachmem(fast, 0, &apr->membus, -1);
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1); aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    assert(!apr->pulse);
    for (i = 0; i < 16; ++i)
        *getmemref(&apr->membus, i, 1, NULL) = regs[i];
    for (i = 0; i < n; ++i)
        *getmemref(&apr->membus, ENTRY+i, 1, NULL) = image[i];
    *getmemref(&apr->membus, RANGE_DATA, 1, NULL) = data;
    fetches = 0; requests = 0; stopped = 0; key_now = key;
    current = apr; apr->pc = ENTRY; apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 100000 && !stopped && apr->pulse; ++i)
        aprcycle(apr);
    current = NULL;
    assert(stopped && fetches > 1);
    for (i = 0; i < n; ++i)
        assert(*getmemref(&apr->membus, ENTRY+i, 1, NULL) == image[i]);
    assert(*getmemref(&apr->membus, RANGE_DATA, 1, NULL) == data);
    for (i = 1; i < fetches; ++i)
        printf("INTERVAL %u %u %06o %06o %llu\n", key, i-1,
               pcs[i-1], pcs[i], (unsigned long long)(clocks[i]-clocks[i-1]));
    printf("REG %u %06o", key, pcs[fetches-1]);
    for (i = 0; i < 16; ++i)
        printf(" %012llo", (unsigned long long)*getmemref(&apr->membus, i, 1, NULL));
    printf("\nDONE %u %u\n", key, requests);
    chanfree(apr->clkchan); chanfree(apr->rptchan); chanfree(rtcchan);
    free(((CMem *)core->module)->filename); free(((CMem *)core->module)->core);
    free(core->module); free(core);
    free(((CMem *)other->module)->filename); free(((CMem *)other->module)->core);
    free(other->module); free(other);
    free(fast->module); free(fast); free(apr);
}

int threadmain(int argc, char **argv)
{
    unsigned int key, n, i;
    unsigned long long v;
    word image[MAX_WORDS], regs[16], data;
    int got;
    (void)argc; (void)argv; debugfp = stderr;
    while ((got = scanf("%u %u %o %o %llo", &key, &n,
                        &stop0, &stop1, &v)) == 5) {
        assert(n <= MAX_WORDS && v <= FW); data = v;
        for (i = 0; i < 16; ++i) {
            assert(scanf("%llo", &v) == 1 && v <= FW); regs[i] = v;
        }
        for (i = 0; i < n; ++i) {
            assert(scanf("%llo", &v) == 1 && v <= FW); image[i] = v;
        }
        probe_range(key, n, image, regs, data);
    }
    return got != EOF || ferror(stdin);
}
