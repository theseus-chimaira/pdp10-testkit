/* Type 166 Boolean, halfword and test instructions with all four
 * fixed outer addressing classes.  The direct probe checks both
 * destinations and the next PC against independent word operations.
 * These are nominal samples, not arbitrary effective-address bounds. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static void addressed_pc(const char *kind, unsigned int op,
                         unsigned int ea, unsigned int form,
                         unsigned int key, unsigned int pc)
{
    unsigned int y = ea, x = 0, ind = 0;
    if (form & 2) {
        cell(OUTPTR, ea, ea, FW);
        y = OUTPTR; ind = 1;
    }
    if (form & 1) {
        x = 5; y = (y - 1) & RT;
        cell(x, 1, 1, FW);
    }
    probe(kind, op, 1, x, ind, y, pc, 4 * key + form);
}

static void logical_address_samples(void)
{
    static const word patterns[] = {0, FW, F0, 0525252123456ULL,
                                   0314712765432ULL};
    unsigned int family, op, group, mode, f, k, af, addr;
    word a, b, result;
    for (family = 0; family < 2; ++family)
        for (group = 0; group < 16; ++group)
            for (mode = 0; mode < 4; ++mode)
                for (f = 0; f < (mode == 1 ? 1U : 2U); ++f)
                    for (k = 0; k < sizeof patterns / sizeof patterns[0]; ++k)
                        for (af = 0; af < 4; ++af) {
                            op = (family ? 0500 : 0400) + 4 * group + mode;
                            a = patterns[k];
                            addr = mode == 1 ? (unsigned int)(patterns[(k+3)%5] & RT)
                                 : f ? DATA : 3;
                            b = mode == 1 ? addr : patterns[(k+3)%5];
                            result = family ?
                                halfword(group, mode == 2 ? a : b,
                                         mode >= 2 ? b : a) :
                                logic(group, a, b) & FW;
                            cell(1, a, mode == 2 ? a : result, FW);
                            if (mode != 1)
                                cell(addr, b, mode >= 2 ? result : b, FW);
                            addressed(family ?
                                      (mode == 1 ? "half-immediate" :
                                       f ? "half-core" : "half-ac") :
                                      (mode == 1 ? "logic-immediate" :
                                       f ? "logic-core" : "logic-ac"),
                                      op, 1, addr, af, k);
                        }
}

static void test_address_samples(void)
{
    unsigned int op, mode, f, k, addr, c, af, skip;
    word a, b, mask, result;
    for (op = 0600; op <= 0677; ++op) {
        mode = (op >> 4) & 3;
        c = (op >> 1) & 3;
        for (f = 0; f < ((op & 010) ? 2U : 1U); ++f)
            for (k = 0; k < 4; ++k)
                for (af = 0; af < 4; ++af) {
                    a = k == 0 ? 0 : k == 1 ? FW :
                        k == 2 ? F0 : 0525252123456ULL;
                    addr = op & 010 ? (f ? DATA : 3) : 0123456;
                    b = op & 010 ? 0123456654321ULL : addr;
                    mask = op & 1 ? ((b & RT) << 18) | (b >> 18) : b;
                    result = mode == 0 ? a : mode == 1 ? a & ~mask :
                             mode == 2 ? a ^ mask : a | mask;
                    skip = c == 1 ? !(a & mask) : c == 2 ? 1 :
                           c == 3 ? !!(a & mask) : 0;
                    cell(1, a, result & FW, FW);
                    if (op & 010) cell(addr, b, b, FW);
                    addressed_pc(!(op & 010) ? "test-immediate" :
                                 f ? "test-core" : "test-ac",
                                 op, addr, af, k, ENTRY + 1 + skip);
                }
    }
}

int threadmain(int argc, char **argv)
{
    (void)argc; (void)argv; debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    logical_address_samples();
    test_address_samples();
    return 0;
}
