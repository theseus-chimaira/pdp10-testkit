/* Direct APR timing probe, including execution in Type 162 fast memory.
 * The batch loader intentionally rejects low-address execution. This
 * test uses the real processor instead of weakening the loader guard.
 * Complete IT0-to-IT0 intervals are logical timing estimates, not
 * independently verified physical times. */
#include "apr.c"
#include <stdarg.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *current;
static unsigned int fetches;
static uint64_t first, second;

void trace(char *fmt, ...)
{
    va_list ap;
    const char *name;
    if (!current || strcmp(fmt, "pulse %s\n"))
        return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
    if (strcmp(name, "it0"))
        return;
    if (++fetches == 1)
        first = current->pulse_clock;
    else if (fetches == 2)
        second = current->pulse_clock;
}
void debug(char *fmt, ...) { (void)fmt; }
void err(char *fmt, ...) { (void)fmt; abort(); }
void addtask(Task t) { (void)t; }

static word instruction(unsigned int op, unsigned int ac, unsigned int addr)
{
    return (word)op << 27 | (word)ac << 23 | addr;
}

static uint64_t probe(const char *name, unsigned int op, word a, word b,
                  unsigned int immediate, word expected, word low, int pair,
                  int corecode, unsigned int ticks)
{
    Apr *apr;
    Mem *core, *fast;
    unsigned int entry = corecode ? 01000 : 010;
    unsigned int operand = corecode ? 01010 : 3;
    unsigned int i;
    apr = (Apr *)makeapr(0, NULL);
    core = makecoremem("/dev/null", 040000);
    fast = makefastmem(0);
    core->poweron(core);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    apr_set_power(apr, 1);
    aprcycle(apr);
    while (apr->pulse)
        aprcycle(apr);
    *getmemref(&apr->membus, 1, 1, NULL) = a;
    *getmemref(&apr->membus, operand, 1, NULL) = b;
    *getmemref(&apr->membus, entry, 1, NULL) =
        instruction(op, 1, immediate ? (unsigned int)b : operand);
    *getmemref(&apr->membus, entry + 1, 1, NULL) =
        instruction(0254, 4, 0);
    fetches = 0;
    current = apr;
    apr->pc = entry;
    apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 10000 && fetches < 2 && apr->pulse; ++i)
        aprcycle(apr);
    current = NULL;
    if (fetches != 2 || *getmemref(&apr->membus, 1, 1, NULL) != expected) {
        fprintf(stderr, "%s: fetches %u, got %012llo expected %012llo\n",
            name, fetches, (unsigned long long)*getmemref(&apr->membus,1,1,NULL),
            (unsigned long long)expected);
        exit(1);
    }
    if (pair && *getmemref(&apr->membus, 2, 1, NULL) != low) {
        fprintf(stderr, "%s: incorrect second result word\n", name);
        exit(1);
    }
    if (ticks && second - first != ticks) {
        fprintf(stderr, "%s: expected %u ticks, got %llu\n", name,
                ticks, (unsigned long long)(second - first));
        exit(1);
    }
    if (ticks)
        printf("%s\t%s\t%llu\n", name, corecode ? "core161c" : "fast162",
               (unsigned long long)(second-first));
    return second - first;
}

static uint64_t rng = 166;

static word random_word(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng & FW;
}

int threadmain(int argc, char **argv)
{
    int core;
    unsigned int i;
    uint64_t sum_mul = 0, sum_div = 0;
    (void)argc; (void)argv;
    debugfp = stderr;
    rtcchan = chancreate(sizeof(RtcMsg), 128);
    puts("instruction\tmemory\tticks");
    for (core=0; core<2; ++core) {
        probe("MOVE",0200,0,7,0,7,0,0,core,core ? 8471 : 1981);
        probe("MOVEI",0201,0,7,1,7,0,0,core,core ? 3971 : 1601);
        probe("ADD",0270,17,3,0,20,0,0,core,core ? 8661 : 2651);
        probe("SUB",0274,17,3,0,14,0,0,core,core ? 8881 : 2871);
        probe("IMUL",0220,17,3,0,51,0,0,core,core ? 15902 : 9892);
        probe("IDIV",0230,17,3,0,5,0,0,core,core ? 22396 : 16386);
        probe("AND",0404,7,3,0,3,0,0,core,core ? 8471 : 2461);
        probe("ASH18",0240,1,18,1,1UL<<18,0,0,core,core ? 6000 : 3630);
        probe("FAD",0140,0201400000000,0202400000000,0,0202600000000,0,0,core,core ? 10312 : 4302);
        probe("FSB",0150,0202400000000,0201400000000,0,0201400000000,0,0,core,core ? 11716 : 5706);
        probe("FMP",0160,0201600000000,0202400000000,0,0202600000000,0,0,core,core ? 15272 : 9262);
        probe("FDV",0170,0202600000000,0202400000000,0,0201600000000,0,0,core,core ? 20377 : 14367);
    }
    /* Sample the full positive 35-bit magnitude range for MUL and
     * signed 36-bit operands for IDIV. These are diagnostic samples,
     * not the unspecified distribution used in the DEC class table.
     * Products are split independently into base-2^18 partial terms. */
    for (i = 0; i < 32; ++i) {
        word a = random_word() & (F0 - 1);
        word b = random_word() & (F0 - 1);
        word l = (a & RT) * (b & RT);
        word m = (a >> 18) * (b & RT) + (b >> 18) * (a & RT);
        word h = (a >> 18) * (b >> 18);
        word tail = l + ((m & 0377777) << 18);
        word high = (h << 1) + (m >> 17) + (tail >> 35);
        word low = tail & (F0 - 1);
        int64_t x, y, q, rem;
        sum_mul += probe("MUL-sample", 0224, a, b, 0,
                         high, low, 1, 0, 0);
        x = (int64_t)random_word();
        y = (int64_t)random_word();
        if (x & F0) x -= (int64_t)FCRY;
        if (y & F0) y -= (int64_t)FCRY;
        if (!y) y = 1;
        if (x == -(int64_t)F0) x++;
        q = x / y;
        rem = x % y;
        sum_div += probe("IDIV-sample", 0230, (word)x & FW,
                         (word)y & FW, 0, (word)q & FW, (word)rem & FW,
                         1, 0, 0);
    }
    if (sum_mul != 458704 || sum_div != 629282) {
        fprintf(stderr, "sample cost totals changed: %llu %llu\n",
                (unsigned long long)sum_mul, (unsigned long long)sum_div);
        return 1;
    }
    printf("MUL positive sample mean: %.2f ticks (n=32)\n", sum_mul / 32.0);
    printf("IDIV signed sample mean: %.2f ticks (n=32)\n", sum_div / 32.0);
    puts("AAP complete instruction reference probes: PASS");
    return 0;
}
