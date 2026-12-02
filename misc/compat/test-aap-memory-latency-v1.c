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
    puts("AAP Type 166 memory service, handshake and bank timing: PASS");
    return 0;
}
