/* Noncanonical Type 166 shift counts.  Bits 19..27 of the effective
 * address do not contribute to the count.  Reuse the independent
 * one-bit result oracle and IT0 measurement harness. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

int threadmain(int argc, char **argv)
{
    static const unsigned int ops[] = {0240,0241,0242,0244,0245,0246};
    static const unsigned int middle[] = {0,0400,0125400,0377400};
    unsigned int i, j, sign, low, ea, form, k, cases = 0;
    int n;
    word a, b, h, l;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    for (i = 0; i < sizeof ops / sizeof ops[0]; ++i)
        for (j = 0; j < sizeof middle / sizeof middle[0]; ++j)
            for (sign = 0; sign < 2; ++sign)
                for (low = 0; low < 256; ++low)
                    for (form = 0; form < 2; ++form) {
                        n = (int)low - 256 * (int)sign;
                        ea = (sign ? 0400000 : 0) | middle[j] | low;
                        a = 0623456701234ULL;
                        b = 0254321076543ULL;
                        h = a;
                        l = b;
                        shift_result(ops[i], n, &h, &l);
                        cell(1, a, h, FW);
                        cell(2, b, l, FW);
                        k = ((j * 2 + sign) * 256 + low);
                        addressed("shift-alias-v24", ops[i], 1, ea, form, k);
                        assert(second - first ==
                               (ops[i] >= 0244 ? 5550U : 4650U)
                               + 75U * (n < 0 ? -n : n)
                               + (form ? 645 + carry_extra((ea-1)&RT, 1, 0) : 0));
                        ++cases;
                    }
    assert(cases == 24576);
    fprintf(stderr, "Type 166 shift aliases: %u result/timing checks PASS\n", cases);
    return 0;
}
