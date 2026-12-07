/* Ordinary static MD opcode extensions. Independent word and PC
 * oracles; verify every fast AC, the operand and indirect pointer.
 * One bank, executive mode, no interrupt or pointer-cell alias. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, ind, y, ea, ptr, mode, imm, i, c;
    unsigned long long av, bv, xv;
    word a, b, v, r, mask, before, after;
    int got, store_ac, store_e, skip;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %u %o %o %o %llo %llo %llo",
                         &key, &op, &ac, &x, &ind, &y, &ea, &ptr,
                         &av, &bv, &xv)) == 11) {
        a = av; b = bv; mode = op & 3;
        imm = op >= 0600 ? !(op & 010) : op == 0355 ? 0 : mode == 1;
        assert(ac < 16 && x < 16 && ind <= 1);
        assert(a <= FW && b <= FW && xv <= FW);
        assert(((y + (x ? xv : 0)) & RT) == (ind ? ptr : ea));
        assert(!x || ac != x || a == xv);
        assert(imm || ea != ac || b == a);
        assert(imm || !x || ea != x || b == xv);
        assert(!imm || b == ea);
        assert(imm || (ea < 040000 && (ea < ENTRY || ea > ENTRY+2)));
        assert(!ind || (ptr < 040000 && ptr != ac && ptr != x &&
                        (imm || ptr != ea) && (ptr < ENTRY || ptr > ENTRY+2)));
        v = imm ? ea : b;
        store_ac = mode != 2; store_e = mode >= 2; skip = 0;
        if (op >= 0200 && op <= 0217) {
            r = mode == 2 ? a : v;
            if (op & 010) {
                if (!(op & 4) || (r & F0)) r = -r;
            } else if (op & 4) r = ((r & RT) << 18) | (r >> 18);
            if (mode == 3 && !ac) store_ac = 0;
        } else if (op == 0250) {
            r = b; store_ac = store_e = 1;
        } else if (op >= 0270 && op <= 0277) {
            r = (op & 4) ? a - v : a + v;
        } else if (op == 0355) {
            r = (b + 1) & FW; store_e = 1; store_ac = ac != 0;
            skip = !(r & F0);
        } else if (op >= 0400 && op <= 0477) {
            r = logic((op >> 2) & 017, a, v);
        } else if (op >= 0500 && op <= 0577) {
            r = halfword((op >> 2) & 017, mode == 2 ? a : v,
                         mode >= 2 ? b : a);
            if (mode == 3 && !ac) store_ac = 0;
        } else if (op >= 0600 && op <= 0677) {
            mask = op & 1 ? ((v & RT) << 18) | (v >> 18) : v;
            c = (op >> 1) & 3;
            skip = c == 1 ? !(a & mask) : c == 2 ? 1 : c == 3 ? !!(a & mask) : 0;
            c = (op >> 4) & 3;
            r = c == 0 ? a : c == 1 ? a & ~mask : c == 2 ? a ^ mask : a | mask;
            store_ac = c != 0; store_e = 0;
        } else abort();
        r &= FW;
        for (i = 0; i < 16; ++i) {
            before = (012345670123ULL + i * 010203) & FW;
            if (i == ac) before = a;
            else if (!imm && i == ea) before = b;
            else if (x && i == x) before = xv;
            else if (ind && i == ptr) before = ea;
            after = before;
            if (store_ac && i == ac) after = r;
            if (store_e && i == ea) after = op == 0250 ? a : r;
            cell(i, before, after, FW);
        }
        if (!imm && ea >= 16) cell(ea, b, store_e ? (op == 0250 ? a : r) : b, FW);
        if (ind && ptr >= 16) cell(ptr, ea, ea, FW);
        probe("static-exchange-v242", op, ac, x, ind, y, ENTRY+1+skip, key);
    }
    return got != EOF || ferror(stdin);
}
