/* Test-only observer for existing AAP instruction milestone oracles.
 * Use the real APR pulse callback and native batch loader. No change to
 * the production simulator, its timing, or its console diagnostics. */
#include "apr.c"
#include "p10run-batch.h"
#include <stdarg.h>
#include <inttypes.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *current;
static unsigned long starts;
static int halt_seen, halt_complete;
static int emit_events = 1;

void trace(char *fmt, ...)
{
    const char *name, *event = NULL;
    va_list ap;
    if (!current || strcmp(fmt, "pulse %s\n"))
        return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
    if (!strcmp(name, "it0")) {
        ++starts;
        event = "IT0";
    } else if (!strcmp(name, "et0a")) {
        event = "ET0A";
        if (current->ir_jrst && (current->ir & H10) && !current->ex_user)
            halt_seen = 1;
    } else if (!strcmp(name, "st7") && halt_seen && !current->run) {
        halt_complete = 1;
    }
    if (event && emit_events)
        fprintf(stderr, "AAP_TIMING_V1 %s tick=%" PRIu64
                " pc=%06o inst=%03o\n", event, current->pulse_clock,
                (unsigned)current->pc, (unsigned)current->inst);
}
void debug(char *fmt, ...) { (void)fmt; }
void addtask(Task t) { (void)t; }
void err(char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(1);
}

static int deposit(void *ctx, unsigned long a, uint64_t value)
{
    word *p;
    if (a > 0777777UL) return 0;
    p = getmemref(&((Apr *)ctx)->membus, (hword)a, 1, NULL);
    if (!p) return 0;
    *p = value;
    return 1;
}

static int examine(void *ctx, unsigned long a, uint64_t *value)
{
    word *p;
    if (a > 0777777UL) return 0;
    p = getmemref(&((Apr *)ctx)->membus, (hword)a, 1, NULL);
    if (!p) return 0;
    *value = *p;
    return 1;
}

static const char *execute(void *ctx, unsigned long entry, unsigned long budget,
                           unsigned long *pc, unsigned long *count)
{
    Apr *apr = ctx;
    unsigned long i;
    starts = 0;
    halt_seen = halt_complete = 0;
    apr->pc = (hword)entry;
    apr->run = 1;
    current = apr;
    pulse(apr, &it0, 1);
    for (i = 0; i < 1000000UL && starts < budget && apr->pulse &&
         !halt_complete; ++i)
        aprcycle(apr);
    current = NULL;
    *pc = apr->pc;
    *count = starts;
    if (halt_complete && !apr->run)
        return "HALT";
    return starts >= budget ? "STEP_LIMIT" : "ERROR";
}

int threadmain(int argc, char **argv)
{
    const struct p10batch_ops ops = {deposit, execute, examine};
    Apr *apr;
    Mem *core, *fast;
    unsigned int i;
    if (argc == 3 && !strcmp(argv[2], "--no-trace"))
        emit_events = 0;
    else if (argc != 2) return 125;
    debugfp = stderr;
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr = (Apr *)makeapr(0, NULL);
    /* Preserve the original console fixtures' Moby and Type 162 setup. */
    core = (Mem *)make256kmem(0, NULL);
    fast = makefastmem(0);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    if (apr->pulse) err("AAP test: power clear did not settle");
    return p10batch_run(argv[1], apr, &ops);
}
