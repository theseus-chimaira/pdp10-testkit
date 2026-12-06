/* Exact emitted AC/X shift shapes, including redundant count bits.
 * Y is an effective count, never an address of a fetched operand. */
#include <stdint.h>
static void observe_shift_flags(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe_shift_flags
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int seed, expected_flags;

static void observe_shift_flags(const char *name, uint64_t ticks)
{
    unsigned int flags;
    (void)ticks;
    if (strcmp(name, "it0")) return;
    if (!fetches) {
        current->ar_ov_flag = !!(seed & 8);
        current->ar_cry0_flag = !!(seed & 4);
        current->ar_cry1_flag = !!(seed & 2);
        current->ar_pc_chg_flag = !!(seed & 1);
    } else if (fetches == 1) {
        flags = (current->ar_ov_flag ? 8 : 0) |
                (current->ar_cry0_flag ? 4 : 0) |
                (current->ar_cry1_flag ? 2 : 0) |
                (current->ar_pc_chg_flag ? 1 : 0);
        if (flags != expected_flags) {
            fprintf(stderr, "shift flags got %u expected %u\n", flags, expected_flags);
            exit(1);
        }
    }
}

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, y, ea, flags, low_ac;
    unsigned long long av, bv, xv;
    word a, b, h, l, oh, ol;
    int got, n, k;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %o %o %llo %llo %llo %u",
                        &key, &op, &ac, &x, &y, &ea, &av, &bv, &xv, &flags)) == 10) {
        a = av; b = bv; h = a; l = b;
        low_ac = (ac + 1) & 15;
        assert(ac < 16 && x < 16 && flags < 16);
        assert(((y + (x ? xv : 0)) & RT) == ea);
        assert(!x || x != ac || xv == a);
        assert(op < 0244 || !x || x != low_ac || xv == b);
        n = (int)(ea & 0377) - ((ea & 0400000) ? 256 : 0);
        shift_result(op, n, &h, &l);
        seed = expected_flags = flags;
        if ((op == 0240 || op == 0244) && n > 0) {
            /* Overflow is sticky if any discarded magnitude bit
             * differs from the original sign. Check each step with
             * the independent word oracle, without host overflow. */
            oh = a; ol = b;
            for (k = 0; k < n; ++k) {
                if (!!(oh & F0) != !!(oh & (F0 >> 1))) expected_flags |= 8;
                shift_result(op, 1, &oh, &ol);
            }
            assert(oh == h && ol == l);
        }
        cell(ac, a, h, FW);
        if (op >= 0244) cell(low_ac, b, l, FW);
        if (x && x != ac && (op < 0244 || x != low_ac)) cell(x, xv, xv, FW);
        probe("shift-v211", op, ac, x, 0, y, ENTRY + 1, key);
    }
    if (got != EOF || ferror(stdin)) return 1;
    return 0;
}
