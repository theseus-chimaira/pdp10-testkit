/* Measure one outer instruction at a time, with an independent
 * result and next-PC oracle. Core code, Type 162 fast ACs.
 * Timing is IT0-to-IT0, not physical hardware calibration. */
#include "apr.c"
#include <stdarg.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *current;
static unsigned int fetches, next_pc;
static uint64_t first, second;

void trace(char *fmt, ...)
{
    va_list ap;
    const char *name;
    if (!current || strcmp(fmt, "pulse %s\n")) return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
#ifdef PRICE_PULSE_HOOK
    PRICE_PULSE_HOOK(name, current->pulse_clock);
#endif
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

#define ENTRY 01000
#define DATA  01200
#define STACK 01400
#define DEST  01600
#define TARGET 01100

struct cell { unsigned int addr; word before, after, mask; };
static struct cell cells[256];
static unsigned int count;

static void cell(unsigned int addr, word before, word after, word mask)
{
    assert(count < sizeof cells / sizeof cells[0]);
    cells[count++] = (struct cell){addr, before & FW, after & FW, mask};
}

static word ins(unsigned int op, unsigned int ac, unsigned int x,
                unsigned int ind, unsigned int y)
{
    return ((word)op << 27) | ((word)ac << 23) |
           ((word)ind << 22) | ((word)x << 18) | y;
}

static void probe(const char *kind, unsigned int op, unsigned int ac,
                  unsigned int x, unsigned int ind, unsigned int y,
                  unsigned int pc, unsigned int parameter)
{
    Apr *apr = (Apr *)makeapr(0, NULL);
    Mem *core = makecoremem("/dev/null", 040000);
    Mem *fast = makefastmem(0);
    unsigned int i;
    core->poweron(core);
    fast->poweron(fast);
    attachmem(core, 0, &apr->membus, 0);
    attachmem(fast, 0, &apr->membus, -1);
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    assert(!apr->pulse);
    for (i = 0; i < count; ++i)
        *getmemref(&apr->membus, cells[i].addr, 1, NULL) = cells[i].before;
    *getmemref(&apr->membus, ENTRY, 1, NULL) = ins(op, ac, x, ind, y);
    *getmemref(&apr->membus, pc, 1, NULL) = (word)0254200 << 18;
    fetches = 0;
    current = apr;
    apr->pc = ENTRY;
    apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 100000 && fetches < 2 && apr->pulse; ++i)
        aprcycle(apr);
    current = NULL;
    if (fetches != 2 || next_pc != pc || second <= first) {
        fprintf(stderr, "%s %03o parameter %u: fetches %u PC %06o expected %06o\n",
                kind, op, parameter, fetches, next_pc, pc);
        exit(1);
    }
    for (i = 0; i < count; ++i) {
        word got = *getmemref(&apr->membus, cells[i].addr, 1, NULL);
        if ((got ^ cells[i].after) & cells[i].mask) {
            fprintf(stderr, "%s %03o parameter %u: %06o got %012llo expected %012llo\n",
                    kind, op, parameter, cells[i].addr,
                    (unsigned long long)got, (unsigned long long)cells[i].after);
            exit(1);
        }
    }
    printf("%s\t%03o\t%u\t%u\t%llu\n", kind, op, parameter,
           pc != ENTRY+1, (unsigned long long)(second-first));
    count = 0;
    chanfree(apr->clkchan);
    chanfree(apr->rptchan);
    chanfree(rtcchan);
    free(((CMem *)core->module)->filename);
    free(((CMem *)core->module)->core);
    free(core->module); free(core);
    free(fast->module); free(fast);
    free(apr);
}

static int condition(unsigned int c, int relation)
{
    switch (c) {
    case 0: return 0;
    case 1: return relation < 0;
    case 2: return relation == 0;
    case 3: return relation <= 0;
    case 4: return 1;
    case 5: return relation >= 0;
    case 6: return relation != 0;
    default: return relation > 0;
    }
}

static void control(void)
{
    unsigned int c, k, f, addr, pc;
    int a, r;
    for (c = 0; c < 8; ++c)
        for (k = 0; k < 3; ++k) {
            a = (int)k - 1;
            for (f = 0; f < 3; ++f) {
                addr = f == 0 ? 0 : f == 1 ? 3 : DATA;
                cell(1, a, a, FW);
                if (f) cell(addr, 0, 0, FW);
                pc = ENTRY+1+condition(c, a);
                probe(f == 0 ? "cai" : f == 1 ? "cam-ac" : "cam-core",
                      (f ? 0310 : 0300)+c, 1, 0, 0, addr, pc, k);
            }
            cell(1, a, a, FW);
            probe("jump", 0320+c, 1, 0, 0, TARGET,
                  condition(c,a) ? TARGET : ENTRY+1, k);
            for (f = 0; f < 2; ++f) {
                r = a + (f ? -1 : 1);
                cell(1, a, r, FW);
                probe(f ? "soj" : "aoj", (f ? 0360 : 0340)+c, 1,0,0,
                      TARGET, condition(c,r) ? TARGET : ENTRY+1,k);
            }
            for (f = 0; f < 2; ++f) {
                addr = f ? DATA : 3;
                cell(1, 7, a, FW); cell(addr, a, a, FW);
                probe(f ? "skip-core" : "skip-ac", 0330+c,1,0,0,addr,
                      ENTRY+1+condition(c,a),k);
                r = a+1;
                cell(1,7,r,FW); cell(addr,a,r,FW);
                probe(f ? "aos-core" : "aos-ac",0350+c,1,0,0,addr,
                      ENTRY+1+condition(c,r),k);
                r = a-1;
                cell(1,7,r,FW); cell(addr,a,r,FW);
                probe(f ? "sos-core" : "sos-ac",0370+c,1,0,0,addr,
                      ENTRY+1+condition(c,r),k);
            }
        }
}

static void bytes(void)
{
    static const unsigned int widths[] = {6,7,8,9,18,36};
    unsigned int i, f, g, pos, addr, ptr, j, rollover;
    word mask, value, old, updated, bp, next;
    for (i = 0; i < sizeof widths / sizeof widths[0]; ++i) {
        unsigned int s = widths[i];
        mask = ((word)1 << s)-1;
        for (f = 0; f < 2; ++f) {
            ptr = f ? DATA : 3;
            for (g = 0; g < 2; ++g) {
                addr = g ? DATA+010 : 4;
                for (j = 0; j < (s == 36 ? 1U : 2U); ++j) {
                    pos = j ? 0 : 36-s;
                    old = 0123456701234;
                    value = (old >> pos) & mask;
                    bp = ((word)pos<<30)|((word)s<<24)|addr;
                    cell(1,0,value,FW); cell(ptr,bp,bp,FW);
                    cell(addr,old,old,FW);
                    probe("ldb",0135,1,0,0,ptr,ENTRY+1,
                          s*1000+pos*10+f*2+g);
                    updated = (old & ~(mask<<pos)) | (mask<<pos);
                    cell(1,mask,mask,FW); cell(ptr,bp,bp,FW);
                    cell(addr,old,updated,FW);
                    probe("dpb",0137,1,0,0,ptr,ENTRY+1,
                          s*1000+pos*10+f*2+g);
                }
                for (rollover = 0; rollover < 2; ++rollover) {
                    pos = rollover ? 0 : 36;
                    bp = ((word)pos<<30)|((word)s<<24)|addr;
                    next = ((word)(36-s)<<30)|((word)s<<24)|(addr+rollover);
                    cell(ptr,bp,next,FW);
                    probe("ibp",0133,0,0,0,ptr,ENTRY+1,
                          s*1000+rollover*10+f*2+g);
                    cell(ptr,bp,next,FW);
                    cell(1,0,(old>>(36-s))&mask,FW);
                    cell(addr+rollover,old,old,FW);
                    probe("ildb",0134,1,0,0,ptr,ENTRY+1,
                          s*1000+rollover*10+f*2+g);
                    cell(ptr,bp,next,FW); cell(1,mask,mask,FW);
                    cell(addr+rollover,old,
                         old | (mask<<(36-s)),FW);
                    probe("idpb",0136,1,0,0,ptr,ENTRY+1,
                          s*1000+rollover*10+f*2+g);
                }
            }
        }
    }
}

static void stack_blt(void)
{
    unsigned int f, addr, i, n;
    word sp = ((word)0777740<<18)|STACK;
    for (f = 0; f < 2; ++f) {
        addr = f ? DATA : 3;
        cell(017,sp,sp+01000001,FW);
        cell(addr,012345,012345,FW); cell(STACK+1,0,012345,FW);
        probe(f ? "push-core" : "push-ac",0261,017,0,0,addr,ENTRY+1,0);
        cell(017,sp+01000001,sp,FW);
        cell(addr,0,012345,FW); cell(STACK+1,012345,012345,FW);
        probe(f ? "pop-core" : "pop-ac",0262,017,0,0,addr,ENTRY+1,0);
    }
    cell(017,sp,sp+01000001,FW); cell(STACK+1,0,ENTRY+1,RT);
    probe("pushj",0260,017,0,0,TARGET,TARGET,0);
    cell(017,sp+01000001,sp,FW); cell(STACK+1,TARGET,TARGET,FW);
    probe("popj",0263,017,0,0,0,TARGET,0);
    for (n = 1; n <= 32; n *= 2) {
        cell(1,((word)DATA<<18)|DEST,0,0); /* PDP-6 BLT AC is undefined. */
        for (i = 0; i < n; ++i) {
            cell(DATA+i,012345+i,012345+i,FW);
            cell(DEST+i,0,012345+i,FW);
        }
        cell(DEST+n,0777,0777,FW);
        probe("blt-core-core",0251,1,0,0,DEST+n-1,ENTRY+1,n);
    }
}

/* Independent Boolean truth functions, in opcode group order. */
static word logic(unsigned int group, word a, word b)
{
    switch (group) {
    case 0: return 0;
    case 1: return a & b;
    case 2: return ~a & b;
    case 3: return b;
    case 4: return a & ~b;
    case 5: return a;
    case 6: return a ^ b;
    case 7: return a | b;
    case 8: return ~(a | b);
    case 9: return ~(a ^ b);
    case 10: return ~a;
    case 11: return ~a | b;
    case 12: return ~b;
    case 13: return a | ~b;
    case 14: return ~(a & b);
    default: return FW;
    }
}

static void logical(void)
{
    unsigned int group, mode, f, addr;
    word a = 0525252123456, b, result;
    for (group = 0; group < 16; ++group)
        for (mode = 0; mode < 4; ++mode)
            for (f = 0; f < (mode == 1 ? 1U : 2U); ++f) {
                addr = mode == 1 ? 0654321 : f ? DATA : 3;
                b = mode == 1 ? addr : 0314712765432;
                result = logic(group,a,b) & FW;
                cell(1,a,mode == 2 ? a : result,FW);
                if (mode != 1)
                    cell(addr,b,mode >= 2 ? result : b,FW);
                probe(mode == 1 ? "logic-immediate" :
                      f ? "logic-core" : "logic-ac",
                      0400+4*group+mode,1,0,0,addr,ENTRY+1,0);
            }
}

/* In self mode the memory word is both source and destination.
 * Otherwise the source/destination pair follows the opcode mode. */
static word halfword(unsigned int group, word source, word dest)
{
    unsigned int right = !!(group & 8), swap = group & 1;
    unsigned int fill = (group >> 1) & 3;
    word h = (source >> ((right ^ swap) ? 0 : 18)) & RT;
    word other = right ? dest >> 18 : dest & RT;
    if (fill == 1) other = 0;
    if (fill == 2) other = RT;
    if (fill == 3) other = h & 0400000 ? RT : 0;
    return right ? (other << 18) | h : (h << 18) | other;
}

static void halves(void)
{
    unsigned int group, mode, f, k, addr;
    word a, b, result;
    for (group = 0; group < 16; ++group)
        for (mode = 0; mode < 4; ++mode)
            for (f = 0; f < (mode == 1 ? 1U : 2U); ++f)
                for (k = 0; k < 2; ++k) {
                    a = k ? 0525252123456 : 0123456654321;
                    addr = mode == 1 ? (k ? 0654321 : 0123456) :
                           f ? DATA : 3;
                    b = mode == 1 ? addr :
                        k ? 0314712765432 : 0765432123456;
                    result = halfword(group, mode == 2 ? a : b,
                                      mode >= 2 ? b : a);
                    cell(1,a,mode == 2 ? a : result,FW);
                    if (mode != 1)
                        cell(addr,b,mode >= 2 ? result : b,FW);
                    probe(mode == 1 ? "half-immediate" :
                          f ? "half-core" : "half-ac",
                          0500+4*group+mode,1,0,0,addr,ENTRY+1,k);
                }
}

/* Test masks: immediate right/left half or full word direct/swapped.
 * The condition is evaluated on the original accumulator, before
 * the optional zero/complement/one modification. */
static void logical_tests(void)
{
    unsigned int op, mode, f, k, addr, c;
    word a, b, mask, result;
    for (op = 0600; op <= 0677; ++op) {
        mode = (op >> 4) & 3;
        c = (op >> 1) & 3;
        for (f = 0; f < ((op & 010) ? 2U : 1U); ++f)
            for (k = 0; k < 2; ++k) {
                a = k ? 0525252123456 : 0;
                addr = op & 010 ? (f ? DATA : 3) : 0123456;
                b = op & 010 ? 0123456654321 : addr;
                mask = op & 1 ? ((b & RT)<<18)|(b>>18) : b;
                result = mode == 0 ? a : mode == 1 ? a & ~mask :
                         mode == 2 ? a ^ mask : a | mask;
                cell(1,a,result & FW,FW);
                if (op & 010) cell(addr,b,b,FW);
                probe(!(op & 010) ? "test-immediate" :
                      f ? "test-core" : "test-ac",op,1,0,0,addr,
                      ENTRY+1+(c == 1 ? !(a&mask) : c == 2 ? 1 :
                               c == 3 ? !!(a&mask) : 0),k);
            }
    }
}

/* Shift oracle, using only two 36-bit words and one-bit steps.
 * Arithmetic combined shifts operate on 70 magnitude bits; only
 * a nonzero shift copies the high sign into the low sign. */
static void shift_result(unsigned int op, int n, word *hi, word *lo)
{
    word a = *hi, b = *lo, sign = a & F0;
    word mask = F0-1;
    unsigned int pair = op >= 0244, arithmetic = !(op & 3);
    unsigned int rotate = (op & 3) == 1;
    while (n > 0) {
        word ah = a >> 35, bh = b >> 35;
        if (arithmetic) {
            a = sign | ((a << 1) & mask) |
                (pair ? (b >> 34) & 1 : 0);
            if (pair) b = sign | ((b << 1) & mask);
        } else {
            a = ((a << 1) & FW) | (pair ? bh : rotate ? ah : 0);
            if (pair) b = ((b << 1) & FW) | (rotate ? ah : 0);
        }
        --n;
    }
    while (n < 0) {
        word al = a & 1, bl = b & 1;
        if (arithmetic) {
            a = sign | (sign >> 1) | ((a & mask) >> 1);
            if (pair) b = sign | (al << 34) | ((b & mask) >> 1);
        } else {
            a = (a >> 1) | ((rotate ? (pair ? bl : al) : 0) << 35);
            if (pair) b = (b >> 1) | (al << 35);
        }
        ++n;
    }
    *hi = a; *lo = b;
}

static void shifts(void)
{
    static const unsigned int ops[] = {0240,0241,0242,0244,0245,0246};
    unsigned int i, k, f, addr, index;
    int n, limit;
    word a,b,h,l;
    for (i = 0; i < sizeof ops / sizeof ops[0]; ++i) {
        limit = ops[i] >= 0244 ? 72 : 36;
        for (n = -limit; n <= limit; ++n)
            for (k = 0; k < 2; ++k)
                for (f = 0; f < 2; ++f) {
                    a = k ? 0623456701234 : 0123456701234;
                    b = k ? 0254321076543 : 0654321076543;
                    h = a; l = b;
                    shift_result(ops[i],n,&h,&l);
                    cell(1,a,h,FW);
                    cell(2,b,l,FW);
                    index = f ? 5 : 0;
                    addr = ((unsigned int)n-f)&RT;
                    if (f) cell(index,1,1,FW);
                    probe(f ? "shift-indexed" : "shift-immediate",
                          ops[i],1,index,0,addr,ENTRY+1,
                          2*(unsigned int)(n+256)+k);
                }
    }
}

static void moves_arithmetic(void)
{
    unsigned int group, mode, f, k, addr;
    word a, b, v, result;
    for (group = 0; group < 4; ++group)
        for (mode = 0; mode < 4; ++mode)
            for (f = 0; f < (mode == 1 ? 1U : 2U); ++f)
                for (k = 0; k < 2; ++k) {
                    a = k ? (-7ULL)&FW : 0123456654321;
                    addr = mode == 1 ? 7 : f ? DATA : 3;
                    b = mode == 1 ? addr : k ? (-3ULL)&FW : 0765432123456;
                    v = mode == 2 ? a : b;
                    result = group == 0 ? v :
                             group == 1 ? ((v&RT)<<18)|(v>>18) :
                             group == 2 ? (-v)&FW :
                             (v&F0) ? (-v)&FW : v;
                    cell(1,a,mode == 2 ? a : result,FW);
                    if (mode != 1)
                        cell(addr,b,mode >= 2 ? result : b,FW);
                    probe(mode == 1 ? "move-immediate" :
                          f ? "move-core" : "move-ac",
                          0200+4*group+mode,1,0,0,addr,ENTRY+1,k);
                }
    for (group = 0; group < 2; ++group)
        for (mode = 0; mode < 4; ++mode)
            for (f = 0; f < (mode == 1 ? 1U : 2U); ++f)
                for (k = 0; k < 2; ++k) {
                    a = k ? (-17ULL)&FW : 17;
                    addr = mode == 1 ? 3 : f ? DATA : 3;
                    b = mode == 1 ? addr : k ? (-3ULL)&FW : 3;
                    result = (group ? a-b : a+b)&FW;
                    cell(1,a,mode == 2 ? a : result,FW);
                    if (mode != 1)
                        cell(addr,b,mode >= 2 ? result : b,FW);
                    probe(mode == 1 ? "arithmetic-immediate" :
                          f ? "arithmetic-core" : "arithmetic-ac",
                          0270+4*group+mode,1,0,0,addr,ENTRY+1,k);
                }
    for (group = 0; group < 4; ++group)
        for (mode = 0; mode < 2; ++mode)
            for (f = 0; f < (mode ? 1U : 2U); ++f) {
                addr = mode ? 3 : f ? DATA : 3;
                a = group == 3 ? 0 : 17;
                b = group == 3 ? 17 : 0;
                cell(1,a,group == 0 ? 51 : group == 1 ? 0 : 5,FW);
                cell(2,b,group == 0 ? b : group == 1 ? 51 : 2,FW);
                if (!mode) cell(addr,3,3,FW);
                probe(mode ? "muldiv-immediate" : f ? "muldiv-core" :
                      "muldiv-ac",0220+4*group+mode,1,0,0,addr,ENTRY+1,0);
            }
    for (f = 0; f < 2; ++f) {
        addr = f ? DATA : 3;
        cell(1,7,3,FW); cell(addr,3,7,FW);
        probe(f ? "exch-core" : "exch-ac",0250,1,0,0,addr,ENTRY+1,0);
    }
    probe("jrst",0254,0,0,0,TARGET,TARGET,0);
    probe("jfcl-no-test",0255,0,0,0,TARGET,ENTRY+1,0);
}

static void float_samples(void)
{
    unsigned int group, mode, f, addr;
    word a, b, result;
    /* 1+2=3, 2-1=1, 1.5*2=3, 3/2=1.5. Exact fractions
     * make the rounded/unrounded result oracle independent. */
    static const word left[] = {0201400000000,0202400000000,
                                0201600000000,0202600000000};
    static const word right[] = {0202400000000,0201400000000,
                                 0202400000000,0202400000000};
    static const word results[] = {0202600000000,0201400000000,
                                   0202600000000,0201600000000};
    for (group = 0; group < 4; ++group)
        for (mode = 0; mode < 8; ++mode) {
            /* Long-result forms 1 and rounded-immediate 5 are
             * separate. Do not imply support from these samples. */
            if ((mode & 3) == 1) continue;
            for (f = 0; f < 2; ++f) {
                addr = f ? DATA : 3;
                a = left[group]; b = right[group]; result = results[group];
                cell(1,a,(mode & 3) == 2 ? a : result,FW);
                cell(addr,b,(mode & 3) >= 2 ? result : b,FW);
                probe(f ? "float-core-exact" : "float-ac-exact",
                      0140+8*group+mode,1,0,0,addr,ENTRY+1,0);
            }
        }
    cell(1,0201400000000,0203400000000,FW);
    probe("fsc",0132,1,0,0,2,ENTRY+1,2);
}

int threadmain(int argc, char **argv)
{
    (void)argc; (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    control();
    bytes();
    stack_blt();
    logical();
    halves();
    logical_tests();
    shifts();
    moves_arithmetic();
    float_samples();
    return 0;
}
