/* Direct fast-AC source/destination aliases from the emitted-form
 * inventory. Reuse the independent result oracle and IT0 probe.
 * All register numbers, both result halves, and carry boundaries
 * are covered. No estimate from mixed guest timing is used. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

int threadmain(int argc, char **argv)
{
    static const unsigned int ops[] = {
        0210, 0214, 0400, 0450, 0460, 0474,
        0510, 0514, 0550, 0554, 0560, 0570, 0574
    };
    unsigned int j, ac, k, op;
    word a, r;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    for (j = 0; j < sizeof ops / sizeof ops[0]; ++j) {
        op = ops[j];
        for (ac = 0; ac < 16; ++ac) {
            for (k = 0; k < 78; ++k) {
                if (k < 37) a = ((word)1 << k) - 1;
                else if (k < 74) a = FW ^ (((word)1 << (k-37)) - 1);
                else if (k == 74) a = 0123456654321ULL;
                else if (k == 75) a = 0765432123456ULL;
                else if (k == 76) a = 0525252123456ULL;
                else a = 0252521654321ULL;
                if (op == 0210) r = -a;
                else if (op == 0214) r = a & F0 ? -a : a;
                else if (op < 0500) r = logic((op-0400)/4,a,a);
                else r = halfword((op-0500)/4,a,a);
                cell(ac,a,r & FW,FW);
                probe("word-alias",op,ac,0,0,ac,ENTRY+1,78*ac+k);
            }
        }
    }
    return 0;
}
