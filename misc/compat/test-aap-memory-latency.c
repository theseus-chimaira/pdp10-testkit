/* Type 166 call-to-return timing with actual APR and memory bus.
 * DEC F-67 (162,161C), April 1966, table 1-1, no contention. */
#include "apr.c"
#include <stdarg.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *observed;
static uint64_t ack, rd_restart, wr_restart;

void trace(char *fmt, ...)
{
    va_list ap;
    const char *name;
    if (!observed || strcmp(fmt, "pulse %s\n"))
        return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
    if (!strcmp(name, "mc_addr_ack"))
        ack = observed->pulse_clock;
    else if (!strcmp(name, "mai_rd_rs"))
        rd_restart = observed->pulse_clock;
    else if (!strcmp(name, "mc_wr_rs"))
        wr_restart = observed->pulse_clock;
}
void debug(char *fmt, ...) { (void)fmt; }
void err(char *fmt, ...) { (void)fmt; abort(); }
void addtask(Task t) { (void)t; }

static void call(Apr *apr, Pulse *request, unsigned int delay)
{
    uint64_t start = apr->pulse_clock;
    unsigned int n;
    ack = rd_restart = wr_restart = 0;
    observed = apr;
    apr->sf7 = 1;
    pulse(apr, request, 0);
    for (n = 0; apr->sf7 && n < 100; ++n)
        aprcycle(apr);
    observed = NULL;
    if (apr->sf7 || apr->pulse_clock - start != delay) {
        fprintf(stderr, "%s: expected %u, got %llu\n", request->n,
                delay, (unsigned long long)(apr->pulse_clock - start));
        exit(1);
    }
    /* The reference call-to-return times are unchanged, but
     * the ACK and restart are distinct events. */
    if (request == &mc_rd_rq_pulse || request == &mc_rdwr_rq_pulse) {
        unsigned int gap = apr->ma < 020 && apr->membus.fmem ? 30 : 2070;
        assert(ack && rd_restart == start + delay - 50);
        assert(rd_restart - ack == gap && !wr_restart);
    } else if (request == &mc_wr_rq_pulse) {
        assert(ack && wr_restart == start + delay - 50);
        assert(wr_restart - ack == 70 && !rd_restart);
    } else {
        assert(!ack && !rd_restart && wr_restart == start + 215);
    }
}

static void nop(void *arg) { (void)arg; }

static void idle(Apr *apr, unsigned int ticks)
{
    Pulse marker = { nop, "idle" };
    uint64_t end = apr->pulse_clock + ticks;
    pulse(apr, &marker, ticks);
    while (apr->pulse_clock < end)
        aprcycle(apr);
}

int threadmain(int argc, char **argv)
{
    Apr *apr;
    Mem *core, *other, *fast;
    unsigned int i;
    (void)argc;
    (void)argv;
    apr = (Apr *)makeapr(0, NULL);
    core = makecoremem("/dev/null", 040000);
    other = makecoremem("/dev/null", 040000);
    other->poweron(other);
    attachmem(other, 0, &apr->membus, 1);
    fast = makefastmem(0);
    core->poweron(core);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    apr->sw_power = apr->powered = 1;
    for (i = 0; i < MAXPULSE; ++i)
        pfree(apr, &apr->pulses[i]);

    for (i = 0; i < 3; ++i) {
        /* Fast AC, core operand, and low core with no fast module. */
        word *value;
        apr->ma = i == 1 ? 01000 : 2;
        if (i == 2)
            apr->membus.fmem = nil;
        value = getmemref(&apr->membus, apr->ma, 1, NULL);
        *value = 0123;
        idle(apr, 4700);
        call(apr, &mc_rd_rq_pulse, i == 0 ? 380 : 2750);
        assert(apr->c.mb == 0123 && *value == 0123);
        idle(apr, 4700);
        apr->c.mb = apr->n.mb = 0456;
        call(apr, &mc_wr_rq_pulse, i == 0 ? 420 : 750);
        assert(*value == 0456);
        idle(apr, 4700);
        call(apr, &mc_rdwr_rq_pulse, i == 0 ? 380 : 2750);
        assert(apr->c.mb == 0456);
        apr->c.mb = apr->n.mb = 0677;
        call(apr, &mc_rd_wr_rs_pulse, 265);
        assert(*value == 0677);
    }
    /* Same bank must wait; another bank need not wait for restoration. */
    idle(apr, 4700);
    apr->ma = 01000;
    call(apr, &mc_rd_rq_pulse, 2750);
    call(apr, &mc_rd_rq_pulse, 4700);
    apr->ma = 041000;
    call(apr, &mc_rd_rq_pulse, 2750);
    apr->ma = 01000;
    call(apr, &mc_rd_rq_pulse, 2750);
    /* A delayed write restart must extend the bank deadline, not
     * merely expire the original read cycle while waiting for data. */
    idle(apr, 4700);
    call(apr, &mc_rdwr_rq_pulse, 2750);
    idle(apr, 10000);
    apr->c.mb = apr->n.mb = 012345;
    call(apr, &mc_rd_wr_rs_pulse, 265);
    call(apr, &mc_rd_rq_pulse, 4865);
    assert(apr->c.mb == 012345);
    /* A write-only cycle can also wait at CMC T5. Delay the
     * pending CPU restart pulse to exercise that memory-side path. */
    idle(apr, 4700);
    apr->c.mb = apr->n.mb = 076543;
    ack = rd_restart = wr_restart = 0;
    observed = apr;
    apr->sf7 = 1;
    pulse(apr, &mc_wr_rq_pulse, 0);
    for (i = 0; !ack && i < 100; ++i)
        aprcycle(apr);
    assert(ack && !wr_restart && apr->sf7);
    rempulse(apr, &mc_wr_rs);
    pulse(apr, &mc_wr_rs, 10000);
    for (i = 0; apr->sf7 && i < 100; ++i)
        aprcycle(apr);
    observed = NULL;
    assert(!apr->sf7 && wr_restart - ack == 10000);
    call(apr, &mc_rd_rq_pulse, 4865);
    assert(apr->c.mb == 076543);
    /* Relocation is a processor delay, not part of the bank cycle.
     * Low accumulator addresses remain unrelocated in user mode. */
    apr->membus.fmem = fast;
    apr->ex_user = 1;
    apr->pr = 0377;
    apr->rlr = 020;
    apr->ma = 01000;
    idle(apr, 4700);
    *getmemref(&apr->membus, 041000, 1, NULL) = 0123456;
    call(apr, &mc_rd_rq_pulse, 2850);
    assert(apr->c.mb == 0123456);
    call(apr, &mc_rd_rq_pulse, 4700);
    idle(apr, 4700);
    apr->c.mb = apr->n.mb = 0765432;
    call(apr, &mc_wr_rq_pulse, 850);
    assert(*getmemref(&apr->membus, 041000, 1, NULL) == 0765432);
    idle(apr, 4700);
    call(apr, &mc_rdwr_rq_pulse, 2850);
    apr->c.mb = apr->n.mb = 0123;
    call(apr, &mc_rd_wr_rs_pulse, 265);
    assert(*getmemref(&apr->membus, 041000, 1, NULL) == 0123);
    apr->ma = 2;
    call(apr, &mc_rd_rq_pulse, 380);
    apr->ex_user = 0;
    idle(apr, 4700);

    /* Configure a single pair; reject missing pairs and invalid masks
     * without changing the existing mapping. Verify every address,
     * including the underlying bank's physical word offset. */
    assert(interleavemem(&apr->membus, 1));
    assert(!interleavemem(&apr->membus, 2));
    assert(!interleavemem(&apr->membus, 0400));
    for (i = 0; i < 0100000; ++i) {
        CMem *bank = (i & 1 ? other : core)->module;
        unsigned int offset = (i & 037776) | (i >> 14);
        assert(getmemref(&apr->membus, i, 0, NULL) ==
               &bank->core[offset]);
    }
    assert(getmemref(&apr->membus, 2, 1, NULL) ==
           &((FMem *)fast->module)->ff[2]);
    for (i = 0; i < 4; ++i) {
        static const hword addresses[] = {01000, 01001, 041000, 041001};
        *getmemref(&apr->membus, addresses[i], 1, NULL) = 0700 + i;
    }
    /* Alternating banks are free; a same-bank access waits. */
    apr->ma = 01000;
    call(apr, &mc_rd_rq_pulse, 2750);
    assert(apr->c.mb == 0700);
    apr->ma = 01001;
    call(apr, &mc_rd_rq_pulse, 2750);
    assert(apr->c.mb == 0701);
    apr->ma = 041001;
    call(apr, &mc_rd_rq_pulse, 4700);
    assert(apr->c.mb == 0703);
    apr->ma = 041000;
    call(apr, &mc_rd_rq_pulse, 2750);
    assert(apr->c.mb == 0702);
    idle(apr, 4700);
    call(apr, &mc_rdwr_rq_pulse, 2750);
    apr->c.mb = apr->n.mb = 0777;
    call(apr, &mc_rd_wr_rs_pulse, 265);
    assert(*getmemref(&apr->membus, 041000, 1, NULL) == 0777);
    /* Relocation precedes interleaving, including a change of MA21. */
    apr->ex_user = 1;
    apr->ma = 01000;
    idle(apr, 4700);
    call(apr, &mc_rd_rq_pulse, 2850);
    assert(apr->c.mb == 0777);
    apr->ma = 01001;
    call(apr, &mc_rd_rq_pulse, 2850);
    assert(apr->c.mb == 0703);
    puts("AAP Type 166 memory service, relocation and interleaving: PASS");
    return 0;
}
