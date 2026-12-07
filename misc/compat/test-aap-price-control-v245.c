/* Independent result/PC oracle for the emitted control shapes.
 * JFCL flags are seeded at the initial IT0 boundary and verified at
 * the following IT0, not inferred from the observed branch. */
#include <stdint.h>
static void control_flags(const char *, uint64_t);
#define PRICE_PULSE_HOOK control_flags
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int seed_flags, final_flags;
static int flag_probe;

static void control_flags(const char *name, uint64_t ticks)
{
    unsigned int flags;
    (void)ticks;
    if (!flag_probe || strcmp(name, "it0")) return;
    if (!fetches) {
        current->ar_ov_flag = !!(seed_flags & 8);
        current->ar_cry0_flag = !!(seed_flags & 4);
        current->ar_cry1_flag = !!(seed_flags & 2);
        current->ar_pc_chg_flag = !!(seed_flags & 1);
    } else if (fetches == 1) {
        flags = (current->ar_ov_flag ? 8 : 0) |
                (current->ar_cry0_flag ? 4 : 0) |
                (current->ar_cry1_flag ? 2 : 0) |
                (current->ar_pc_chg_flag ? 1 : 0);
        if (flags != final_flags) {
            fprintf(stderr, "JFCL flags got %u expected %u\n", flags, final_flags);
            exit(1);
        }
    }
}

static int relation(word a, word b)
{
    if ((a ^ b) & F0) return a & F0 ? -1 : 1;
    return a < b ? -1 : a > b ? 1 : 0;
}

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, ind, y, ea, ptr, flags, n, j, pc, c;
    unsigned long long av, bv, xv;
    unsigned int addresses[4];
    word before[4], after[4], a, b, r, mask;
    int got, fetch, store_ac, store_e, taken, jump;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %u %o %o %o %llo %llo %llo %u",
                        &key, &op, &ac, &x, &ind, &y, &ea, &ptr,
                        &av, &bv, &xv, &flags)) == 12) {
        a = av; b = bv; r = a;
        assert(ac < 16 && x < 16 && ind <= 1 && flags < 16);
        assert(((y + (x ? xv : 0)) & RT) == (ind ? ptr : ea));
        fetch = store_ac = store_e = taken = jump = 0;
        c = op & 7;
        flag_probe = op == 0255;
        if (op == 0254) { assert(ac == 0); jump = taken = 1; }
        else if (op == 0255) {
            jump = 1; taken = !!(flags & ac); seed_flags = flags;
            final_flags = (flags | (taken ? 1 : 0)) & ~ac;
        } else if (op >= 0300 && op <= 0317) {
            fetch = !!(op & 010);
            taken = condition(c, relation(a, fetch ? b : ea));
        } else if (op >= 0320 && op <= 0377) {
            fetch = !!(op & 010); jump = !fetch;
            r = fetch ? b : a;
            if (op >= 0360) r = (r - 1) & FW;
            else if (op >= 0340) r = (r + 1) & FW;
            store_ac = fetch ? ac != 0 : op >= 0340;
            store_e = fetch && op >= 0340;
            taken = condition(c, relation(r, 0));
        } else if (op >= 0600 && op <= 0677) {
            fetch = !!(op & 010); mask = fetch ? b : ea;
            if (op & 1) mask = ((mask & RT) << 18) | (mask >> 18);
            c = (op >> 1) & 3;
            taken = c == 1 ? !(a & mask) : c == 2 ? 1 : c == 3 ? !!(a & mask) : 0;
            c = (op >> 4) & 3; store_ac = c != 0;
            r = (c == 0 ? a : c == 1 ? a & ~mask : c == 2 ? a ^ mask : a | mask) & FW;
        } else abort();
        assert(!x || x != ac || a == xv);
        assert(!fetch || ea != ac || b == a);
        assert(!fetch || !x || ea != x || b == xv);
        assert(!ind || (ptr != ac && ptr != x && (!fetch || ptr != ea)));
        n = 0;
        addresses[n] = ac; before[n++] = a;
        if (x && x != ac) { addresses[n] = x; before[n++] = xv; }
        if (fetch && ea != ac && (!x || ea != x)) { addresses[n] = ea; before[n++] = b; }
        if (ind) {
            assert((b & RT) == ea && !(b & 037000000ULL));
            addresses[n] = ptr; before[n++] = b;
        }
        pc = taken ? (jump ? ea : ENTRY + 2) : ENTRY + 1;
        for (j = 0; j < n; ++j) {
            assert(addresses[j] != pc && addresses[j] != ENTRY);
            after[j] = before[j];
            if ((store_ac && addresses[j] == ac) || (store_e && addresses[j] == ea)) after[j] = r;
            cell(addresses[j], before[j], after[j], FW);
        }
        for(j=0;j<16;++j) {
            unsigned int k;
            for(k=0;k<n && addresses[k]!=j;++k) {}
            if(k==n) cell(j,0123456701234ULL+j,0123456701234ULL+j,FW);
        }
        probe("control-v210", op, ac, x, ind, y, pc, key);
    }
    if (got != EOF || ferror(stdin)) return 1;
    return 0;
}
