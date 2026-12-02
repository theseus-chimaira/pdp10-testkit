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

enum memory_mode {
    ALL_FAST, CORE_CODE_DATA, CORE_CODE, ALL_CORE
};

static const char *const memory_names[] = {
    "fast162", "core161c", "core-code-fast-data", "all-core161c"
};

static uint64_t probe(const char *name, unsigned int op, word a, word b,
                  unsigned int immediate, word expected, word low, int pair,
                  enum memory_mode mode, unsigned int ticks, word initial_low)
{
    Apr *apr;
    Mem *core, *fast;
    unsigned int entry = mode == ALL_FAST ? 010 : 01000;
    unsigned int operand = mode == CORE_CODE_DATA || mode == ALL_CORE ? 01010 : 3;
    unsigned int i;
    uint64_t elapsed;
    apr = (Apr *)makeapr(0, NULL);
    core = makecoremem("/dev/null", 040000);
    fast = nil;
    core->poweron(core);
    attachmem(core, 0, &apr->membus, 0);
    if (mode != ALL_CORE) {
        fast = makefastmem(0);
        fast->poweron(fast);
        attachmem(fast, 0, &apr->membus, -1);
    }
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i)
        aprcycle(apr);
    assert(!apr->pulse);
    *getmemref(&apr->membus, 1, 1, NULL) = a;
    *getmemref(&apr->membus, 2, 1, NULL) = initial_low;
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
    elapsed = second - first;
    if (ticks)
        printf("%s\t%s\t%llu\n", name, memory_names[mode],
               (unsigned long long)elapsed);
    chanfree(apr->clkchan);
    chanfree(apr->rptchan);
    chanfree(rtcchan);
    free(((CMem *)core->module)->filename);
    free(((CMem *)core->module)->core);
    free(core->module);
    free(core);
    if (fast) {
        free(fast->module);
        free(fast);
    }
    free(apr);
    return elapsed;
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
    enum memory_mode core;
    unsigned int i;
    uint64_t sum_mul = 0, sum_div = 0;
    uint64_t full_div[2] = {0, 0}, fp[4] = {0, 0, 0, 0};
    uint64_t full_fp[2] = {0, 0};
    /* Preserve exact logical baselines for all four configurations.
     * The historical class figures are diagnostic, not pass limits. */
    static const struct {
        const char *name;
        unsigned int op;
        word left, right;
        unsigned int immediate;
        word result, low;
        int pair;
        unsigned int ticks[4];
    } fixed[] = {
        {"MOVE", 0200, 0, 7, 0, 7, 0, 0, {1981, 8471, 4351, 10350}},
        {"MOVEI", 0201, 0, 7, 1, 7, 0, 0, {1601, 3971, 3971, 5650}},
        {"ADD", 0270, 17, 3, 0, 20, 0, 0, {2651, 8661, 5021, 15050}},
        {"SUB", 0274, 17, 3, 0, 14, 0, 0, {2871, 8881, 5241, 15050}},
        {"IMUL", 0220, 17, 3, 0, 51, 0, 0, {9892, 15902, 12262, 20932}},
        {"IDIV", 0230, 17, 3, 0, 5, 2, 1, {16386, 22396, 18756, 31706}},
        {"AND", 0404, 7, 3, 0, 3, 0, 0, {2461, 8471, 4831, 15050}},
        {"ASH18", 0240, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"ROT18", 0241, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"LSH18", 0242, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"ASHC18", 0244, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"ROTC18", 0245, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"LSHC18", 0246, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"FAD", 0140, 0201400000000, 0202400000000, 0, 0202600000000, 0, 0,
            {4302, 10312, 6672, 15342}},
        {"FSB", 0150, 0202400000000, 0201400000000, 0, 0201400000000, 0, 0,
            {5706, 11716, 8076, 16746}},
        {"FMP", 0160, 0201600000000, 0202400000000, 0, 0202600000000, 0, 0,
            {9262, 15272, 11632, 20302}},
        {"FDV", 0170, 0202600000000, 0202400000000, 0, 0201600000000, 0, 0,
            {14367, 20377, 16737, 25407}},
    };
    (void)argc; (void)argv;
    debugfp = stderr;
    puts("instruction\tmemory\tticks");
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        for (i = 0; i < sizeof fixed / sizeof fixed[0]; ++i)
            probe(fixed[i].name, fixed[i].op, fixed[i].left, fixed[i].right,
                  fixed[i].immediate, fixed[i].result, fixed[i].low,
                  fixed[i].pair, core, fixed[i].ticks[core], 0);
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
                         high, low, 1, ALL_FAST, 0, 0);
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
                         1, ALL_FAST, 0, 0);
    }
    if (sum_mul != 458704 || sum_div != 629282) {
        fprintf(stderr, "sample cost totals changed: %llu %llu\n",
                (unsigned long long)sum_mul, (unsigned long long)sum_div);
        return 1;
    }
    printf("MUL positive sample mean: %.2f ticks (n=32)\n", sum_mul / 32.0);
    printf("IDIV signed sample mean: %.2f ticks (n=32)\n", sum_div / 32.0);
    /* Generate a nonzero high dividend word from an independently
     * known quotient and remainder. Unlike random single-word IDIV,
     * this exercises the ordinary DIV loop with nontrivial quotients. */
    for (i = 0; i < 32; ++i) {
        word d = (random_word() & 0777777777) | 01000000000;
        word q = (random_word() & 0777777777) | 01000000000;
        word r = random_word() % d;
        word n = q * d + r;
        full_div[0] += probe("DIV-positive-sample", 0234, n >> 35, d,
                             0, q, r, 1, ALL_FAST, 0, n & (F0 - 1));
        full_div[1] += probe("DIV-negative-divisor-sample", 0234,
                             n >> 35, (-d) & FW, 0, (-q) & FW, r,
                             1, ALL_FAST, 0, n & (F0 - 1));
    }
    /* Exact positive floating-point results, with alignment distances
     * spanning 1--26 bits. All products fit the 27-bit fraction without
     * rounding; use those exact products as the FDV dividends. */
    for (i = 0; i < 26; ++i) {
        unsigned int shift = i + 1;
        word one = ((word)129 << 27) | ((word)1 << 26);
        word fraction = ((word)1 << 26) >> shift;
        word small = ((word)(129 - shift) << 27) | ((word)1 << 26);
        word difference = ((word)128 << 27) |
                          (((word)1 << 27) - (fraction << 1));
        word a = ((random_word() & 63) + 64) << 20;
        word b = ((random_word() & 63) + 64) << 20;
        word product = a * b;
        word pa = ((word)129 << 27) | a;
        word pb = ((word)129 << 27) | b;
        word pp = product >= ((word)1 << 53) ?
                  ((word)130 << 27) | (product >> 27) :
                  ((word)129 << 27) | (product >> 26);
        fp[0] += probe("FAD-align-sample", 0140, one, small, 0,
                       one | fraction, 0, 0, ALL_FAST, 0, 0);
        fp[1] += probe("FSB-align-sample", 0150, one, small, 0,
                       difference, 0, 0, ALL_FAST, 0, 0);
        fp[2] += probe("FMP-exact-sample", 0160, pa, pb, 0,
                       pp, 0, 0, ALL_FAST, 0, 0);
        fp[3] += probe("FDV-exact-sample", 0170, pp, pb, 0,
                       pa, 0, 0, ALL_FAST, 0, 0);
    }
    printf("DIV positive/negative divisor totals: %llu %llu (n=32 each)\n",
           (unsigned long long)full_div[0], (unsigned long long)full_div[1]);
    printf("FAD/FSB/FMP/FDV totals: %llu %llu %llu %llu (n=26 each)\n",
           (unsigned long long)fp[0], (unsigned long long)fp[1],
           (unsigned long long)fp[2], (unsigned long long)fp[3]);
    /* Unrounded positive full-precision fractions. Independent
     * integer arithmetic fits in 54 bits, including the division
     * numerator. F-65 distinguishes FMP/FDV from rounded forms. */
    for (i = 0; i < 32; ++i) {
        word a = (random_word() & (((word)1 << 26) - 1)) |
                 ((word)1 << 26);
        word b = (random_word() & (((word)1 << 26) - 1)) |
                 ((word)1 << 26);
        word pa = ((word)129 << 27) | a;
        word pb = ((word)129 << 27) | b;
        word product = a * b;
        word pp = product >= ((word)1 << 53) ?
                  ((word)130 << 27) | (product >> 27) :
                  ((word)129 << 27) | (product >> 26);
        word pq = a >= b ?
                  ((word)129 << 27) | ((a << 26) / b) :
                  ((word)128 << 27) | ((a << 27) / b);
        full_fp[0] += probe("FMP-full-sample", 0160, pa, pb, 0,
                            pp, 0, 0, ALL_FAST, 0, 0);
        full_fp[1] += probe("FDV-full-sample", 0170, pa, pb, 0,
                            pq, 0, 0, ALL_FAST, 0, 0);
    }
    if (full_div[0] != 651342 || full_div[1] != 720377 ||
        fp[0] != 141427 || fp[1] != 172731 ||
        fp[2] != 259262 || fp[3] != 415497 ||
        full_fp[0] != 474834 || full_fp[1] != 643794) {
        fputs("Expanded arithmetic cost totals changed\n", stderr);
        return 1;
    }
    printf("FMP/FDV full precision totals: %llu %llu (n=32 each)\n",
           (unsigned long long)full_fp[0], (unsigned long long)full_fp[1]);
    puts("AAP complete instruction reference probes: PASS");
    return 0;
}
