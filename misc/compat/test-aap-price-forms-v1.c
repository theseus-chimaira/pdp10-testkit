/* Direct PDP-6 price fixtures, core instructions and Type 162 ACs.
 * IT0-to-IT0 ticks include the instruction fetch. Independently check
 * result AC, operand preservation and the next instruction address.
 * These are measured model samples, not general timing bounds. */
#include "apr.c"
#include <stdarg.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *current;
static unsigned int fetches;
static unsigned int next_pc;
static uint64_t first, second;

void trace(char *fmt, ...)
{
    va_list ap;
    const char *name;
    if (!current || strcmp(fmt, "pulse %s\n")) return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
    if (strcmp(name, "it0")) return;
    if (++fetches == 1) first = current->pulse_clock;
    else if (fetches == 2) {
        second = current->pulse_clock;
        next_pc = current->pc;
    }
}
void debug(char *fmt, ...) { (void)fmt; }
void err(char *fmt, ...) { (void)fmt; abort(); }
void addtask(Task t) { (void)t; }

enum form { AC_DIRECT, CORE_DIRECT, AC_INDEXED, CORE_INDEXED,
            AC_INDIRECT, CORE_INDIRECT, IMMEDIATE, IMMEDIATE_INDEXED,
            IMMEDIATE_INDIRECT, FORM_COUNT };
static const char *const forms[] = {
    "ac", "core", "ac-indexed", "core-indexed", "ac-indirect",
    "core-indirect", "immediate", "immediate-indexed", "immediate-indirect"
};

static uint64_t measure(unsigned int op, enum form f, word a, word b,
                        word expected, int store)
{
    const unsigned int entry = 01000, pointer = 01020;
    unsigned int ea, y, x = 0, ind = 0, i;
    uint64_t ticks;
    Apr *apr = (Apr *)makeapr(0, NULL);
    Mem *core = makecoremem("/dev/null", 040000);
    Mem *fast = makefastmem(0);
    core->poweron(core);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    assert(!apr->pulse);
    ea = f >= IMMEDIATE ? (unsigned int)b :
         (f == AC_DIRECT || f == AC_INDEXED || f == AC_INDIRECT ? 3 : 01010);
    y = ea;
    if (f == AC_INDEXED || f == CORE_INDEXED || f == IMMEDIATE_INDEXED) {
        x = 5;
        y = (ea - 1) & RT;
        *getmemref(&apr->membus, x, 1, NULL) = 1;
    }
    if (f == AC_INDIRECT || f == CORE_INDIRECT || f == IMMEDIATE_INDIRECT) {
        ind = 1;
        y = pointer;
        *getmemref(&apr->membus, pointer, 1, NULL) = ea;
    }
    *getmemref(&apr->membus, 1, 1, NULL) = a;
    if (f < IMMEDIATE) *getmemref(&apr->membus, ea, 1, NULL) = b;
    *getmemref(&apr->membus, entry, 1, NULL) =
        ((word)op << 27) | ((word)1 << 23) | ((word)ind << 22) |
        ((word)x << 18) | y;
    *getmemref(&apr->membus, entry+1, 1, NULL) = (word)0254200 << 18;
    fetches = 0;
    current = apr;
    apr->pc = entry;
    apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 10000 && fetches < 2 && apr->pulse; ++i) aprcycle(apr);
    current = NULL;
    if (fetches != 2 || next_pc != entry+1 || second <= first ||
        *getmemref(&apr->membus, 1, 1, NULL) != (store ? a : expected) ||
        (f < IMMEDIATE && *getmemref(&apr->membus, ea, 1, NULL) !=
         (store ? expected : b))) {
        fprintf(stderr, "price fixture %03o %s failed: fetches=%u AC=%012llo\n",
                op, forms[f], fetches,
                (unsigned long long)*getmemref(&apr->membus, 1, 1, NULL));
        exit(1);
    }
    ticks = second-first;
    chanfree(apr->clkchan);
    chanfree(apr->rptchan);
    chanfree(rtcchan);
    free(((CMem *)core->module)->filename);
    free(((CMem *)core->module)->core);
    free(core->module);
    free(core);
    free(fast->module);
    free(fast);
    free(apr);
    return ticks;
}

int threadmain(int argc, char **argv)
{
    static const struct {
        const char *name;
        unsigned int op;
        word a, b, result;
        int immediate, store;
    } cases[] = {
        {"MOVE",0200,0,7,7,0,0}, {"MOVEI",0201,0,7,7,1,0},
        {"MOVEM",0202,7,0,7,0,1}, {"MOVN",0210,0,7,FW-6,0,0},
        {"ADD",0270,17,3,20,0,0}, {"ADDI",0271,17,3,20,1,0},
        {"SUB",0274,17,3,14,0,0}, {"SUBI",0275,17,3,14,1,0},
        {"AND",0404,7,3,3,0,0}, {"ANDI",0405,7,3,3,1,0},
        {"IOR",0434,4,3,7,0,0}, {"IORI",0435,4,3,7,1,0},
        {"XOR",0430,7,3,4,0,0}, {"XORI",0431,7,3,4,1,0},
        {"HRRZ",0550,0,0123456000123,0123,0,0},
        {"HLRZ",0554,0,0123456000123,0123456,0,0},
        {"IMUL",0220,17,3,51,0,0}, {"IMULI",0221,17,3,51,1,0}
    };
    unsigned int i;
    enum form f;
    (void)argc; (void)argv;
    debugfp = stderr;
    puts("mnemonic\topcode_octal\tform\tac_input_octal\toperand_octal\tticks");
    for (i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        for (f = AC_DIRECT; f < FORM_COUNT; ++f) {
            uint64_t ticks;
            if ((f >= IMMEDIATE) != cases[i].immediate) continue;
            ticks = measure(cases[i].op, f, cases[i].a, cases[i].b,
                            cases[i].result, cases[i].store);
            printf("%s\t%03o\t%s\t%012llo\t%012llo\t%llu\n",
                   cases[i].name, cases[i].op, forms[f],
                   (unsigned long long)cases[i].a,
                   (unsigned long long)cases[i].b, (unsigned long long)ticks);
        }
    return 0;
}
