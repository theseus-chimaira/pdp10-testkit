/* Type 166 call-to-return timing with actual APR and memory bus.
 * DEC F-67 (162,161C), April 1966, table 1-1, no contention. */
#include "apr.c"

FILE *debugfp;
int dotrace;
Channel *rtcchan;
void trace(char *fmt, ...) { (void)fmt; }
void debug(char *fmt, ...) { (void)fmt; }
void err(char *fmt, ...) { (void)fmt; abort(); }
void addtask(Task t) { (void)t; }

static void call(Apr *apr, Pulse *request, unsigned int delay)
{
    uint64_t start = apr->pulse_clock;
    unsigned int n;
    apr->sf7 = 1;
    pulse(apr, request, 0);
    for (n = 0; apr->sf7 && n < 100; ++n)
        aprcycle(apr);
    if (apr->sf7 || apr->pulse_clock - start != delay) {
        fprintf(stderr, "%s: expected %u, got %llu\n", request->n,
                delay, (unsigned long long)(apr->pulse_clock - start));
        exit(1);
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
    puts("AAP Type 166 memory service and bank timing: PASS");
    return 0;
}
