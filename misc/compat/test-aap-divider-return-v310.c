/* The exact two-word native71 public division return correction.
 * Observe the complete conditional sequence, not just isolated words.
 * Use the same noninterleaved executive core and fast AC configuration
 * as the existing price probes. Never modify production CPU sources. */
#include <stdint.h>
static void return_pulse(const char *, uint64_t);
#define PRICE_PULSE_HOOK return_pulse
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int key_now, requests;
static unsigned int pcs[3];
static uint64_t clocks[3];

static void return_pulse(const char *name, uint64_t ticks)
{
    unsigned int addr, fast;
    if (!strcmp(name, "it0")) {
        assert(fetches < 3);
        pcs[fetches] = current->pc;
        clocks[fetches] = ticks;
    }
    if (!fetches || strcmp(name, "mc_rq_1")) return;
    addr = ((unsigned int)current->rla << 10) | (current->ma & 01777);
    fast = !!(current->membus.c12 & MEMBUS_MA_FMC_SEL1);
    printf("REQ %u %u %u %06o %u %u %u\n", key_now, requests++,
           fetches-1, addr, fast, (unsigned int)current->mc_rd,
           (unsigned int)current->mc_wr);
}

static void pair_probe(unsigned int key, word hi, word lo)
{
    Apr *apr = (Apr *)makeapr(0, NULL);
    Mem *core = makecoremem("/dev/null", 040000);
    Mem *fast = makefastmem(0);
    word before[16], after[16];
    unsigned int i, needed;
    core->poweron(core);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    assert(!apr->pulse);
    for (i = 0; i < 16; ++i)
        before[i] = (012345670123ULL+i*010203)&FW;
    before[1] = hi; before[2] = lo;
    for (i = 0; i < 16; ++i) after[i] = before[i];
    after[2] |= hi&F0;
    for (i = 0; i < 16; ++i)
        *getmemref(&apr->membus, i, 1, NULL) = before[i];
    *getmemref(&apr->membus, ENTRY, 1, NULL) = 0603040400000ULL;
    *getmemref(&apr->membus, ENTRY+1, 1, NULL) = 0661100400000ULL;
    *getmemref(&apr->membus, ENTRY+2, 1, NULL) = (word)0254200 << 18;
    fetches = 0; requests = 0; key_now = key;
    current = apr;
    apr->pc = ENTRY;
    apr->run = 1;
    needed = hi&F0 ? 3 : 2;
    pulse(apr, &it0, 1);
    for (i = 0; i < 100000 && fetches < needed && apr->pulse; ++i)
        aprcycle(apr);
    current = NULL;
    assert(fetches == needed);
    assert(pcs[0] == ENTRY && pcs[needed-1] == ENTRY+2);
    if (needed == 3) assert(pcs[1] == ENTRY+1);
    for (i = 0; i < 16; ++i)
        assert(*getmemref(&apr->membus, i, 1, NULL) == after[i]);
    assert(*getmemref(&apr->membus, ENTRY, 1, NULL) == 0603040400000ULL);
    assert(*getmemref(&apr->membus, ENTRY+1, 1, NULL) == 0661100400000ULL);
    assert(*getmemref(&apr->membus, ENTRY+2, 1, NULL) == ((word)0254200 << 18));
    for (i = 1; i < needed; ++i)
        printf("INTERVAL %u %u %06o %06o %llu\n", key, i-1,
               pcs[i-1], pcs[i], (unsigned long long)(clocks[i]-clocks[i-1]));
    printf("DONE %u %u\n", key, requests);
    chanfree(apr->clkchan);
    chanfree(apr->rptchan);
    chanfree(rtcchan);
    free(((CMem *)core->module)->filename);
    free(((CMem *)core->module)->core);
    free(core->module); free(core);
    free(fast->module); free(fast);
    free(apr);
}

int threadmain(int argc, char **argv)
{
    unsigned int key;
    unsigned long long hi, lo;
    int got;
    (void)argc; (void)argv; debugfp = stderr;
    while ((got = scanf("%u %llo %llo", &key, &hi, &lo)) == 3) {
        assert(hi <= FW && lo < F0);
        pair_probe(key, hi, lo);
    }
    return got != EOF || ferror(stdin);
}
