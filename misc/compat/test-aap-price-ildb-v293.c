/* Exact ILDB 0,(17) word; independent local pointer and result oracle.
 * Observe every fast/core memory request at IT0-to-IT0 boundaries.
 * No CPU source changes. The test owns one noninterleaved core bank. */
#include <stdint.h>
static void request_pulse(const char *, uint64_t);
#define PRICE_PULSE_HOOK request_pulse
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int key_now, requests;

static void request_pulse(const char *name, uint64_t ticks)
{
    unsigned int addr, fast;
    (void)ticks;
    if (fetches != 1 || strcmp(name, "mc_rq_1")) return;
    addr = ((unsigned int)current->rla << 10) | (current->ma & 01777);
    fast = !!(current->membus.c12 & MEMBUS_MA_FMC_SEL1);
    fprintf(stderr, "REQ %u %u %06o %u %u %u\n", key_now,
            requests++, addr, fast, (unsigned int)current->mc_rd,
            (unsigned int)current->mc_wr);
}

int threadmain(int argc, char **argv)
{
    unsigned int key, ptr, ea, p, s, pos, roll, i, base;
    unsigned long long index, value, ac;
    word bp, next, data, result, old, after;
    int got;
    (void)argc; (void)argv; debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %o %u %u %llo %llo %llo",
                        &key, &ptr, &ea, &p, &s, &index, &value, &ac)) == 8) {
        assert(ptr < 040000 && ea < 040000);
        assert(ptr != ENTRY && ptr != ENTRY+1 && ea != ENTRY && ea != ENTRY+1);
        assert((index & RT) == ptr && index <= FW && value <= FW && ac <= FW);
        assert(s >= 1 && s <= 36 && p <= 36);
        roll = p < s;
        pos = roll ? 36-s : p-s;
        /* Restrict rollover to no carry past the low address bit.
         * All direct postincrement data addresses remain installed. */
        assert(!roll || (ea & 1));
        base = ea-roll;
        bp = ((word)p << 30) | ((word)s << 24) | base;
        next = ((word)pos << 30) | ((word)s << 24) | ea;
        assert(ptr != 017 || index == bp);
        assert(ptr != 0 || ac == bp);
        data = ea == ptr ? next : ea == 0 ? ac : ea == 017 ? index : value;
        result = (data >> pos) & (((word)1 << s)-1);
        for (i = 0; i < 16; ++i) {
            old = (012345670123ULL + i*010203) & FW;
            if (i == ptr) old = bp;
            else if (i == 0) old = ac;
            else if (i == 017) old = index;
            else if (i == ea) old = value;
            after = i == 0 ? result : i == ptr ? next : old;
            cell(i, old, after, FW);
        }
        if (ptr >= 16) cell(ptr,bp,next,FW);
        if (ea >= 16 && ea != ptr) cell(ea,value,value,FW);
        key_now = key; requests = 0;
        probe("ildb-v293",0134,0,017,0,0,ENTRY+1,key);
        fprintf(stderr, "DONE %u %u\n",key,requests);
    }
    return got != EOF || ferror(stdin);
}
