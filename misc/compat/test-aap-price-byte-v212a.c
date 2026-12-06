/* Exact emitted byte instruction AC/X shapes. Pointer and data
 * results are computed independently, with physical cell aliases
 * resolved before populating the existing isolated IT0 harness. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, y, ptr, ea, ix, slot, ind, s, p, pos;
    unsigned int n, j, addresses[6];
    unsigned long long pv, av, dv, xv;
    word before[6], after, bp, a, data, index, mask, result, next;
    int got, roll;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %o %o %o %u %o %llo %llo %llo %llo",
                        &key, &op, &ac, &x, &y, &ptr, &ea, &ix, &slot,
                        &pv, &av, &dv, &xv)) == 13) {
        bp = pv; a = av; data = dv; index = xv;
        assert(ac < 16 && x < 16 && ix < 16);
        assert(((y + (x ? index : 0)) & RT) == ptr);
        assert(!x || x != ac || index == a);
        assert(!x || x != ptr || index == bp);
        assert(op == 0133 || ptr != ac || a == bp);
        s = (bp >> 24) & 077; p = (bp >> 30) & 077;
        ind = (bp >> 22) & 1;
        assert(s >= 1 && s <= 36 && p <= (op == 0133 ? 36 : 36-s));
        assert(ix == ((bp >> 18) & 017));
        roll = op == 0133 && p < s;
        pos = op == 0133 ? (roll ? 36-s : p-s) : p;
        next = (bp & (((word)1 << 30)-1)) + roll + ((word)pos << 30);
        mask = ((word)1 << s)-1;
        result = op == 0135 ? (data >> p) & mask :
                 (data & ~(mask << p)) | ((a & mask) << p);
        n = 0;
        addresses[n] = ptr; before[n++] = bp;
        if (op != 0133 && ac != ptr) { addresses[n] = ac; before[n++] = a; }
        if (x && x != ptr && (op == 0133 || x != ac)) {
            addresses[n] = x; before[n++] = index;
        }
        if (op != 0133) {
            assert(!ix || (ix != ac && ix != ptr && ix != x && ix != ea));
            assert(!ind || (slot != ac && slot != ptr && slot != x && slot != ix && slot != ea));
            assert(((bp + (ix ? 1 : 0)) & RT) == (ind ? slot : ea));
            if (ix) { addresses[n] = ix; before[n++] = 1; }
            if (ind) { addresses[n] = slot; before[n++] = ea; }
            if (ea != ptr && ea != ac && (!x || ea != x)) {
                addresses[n] = ea; before[n++] = data;
            } else assert(data == (ea == ptr ? bp : ea == ac ? a : index));
        }
        for (j = 0; j < n; ++j) {
            after = before[j];
            if (op == 0133 && addresses[j] == ptr) after = next;
            if (op == 0135 && addresses[j] == ac) after = result;
            if (op == 0137 && addresses[j] == ea) after = result;
            cell(addresses[j], before[j], after, FW);
        }
        probe("byte-v212a", op, ac, x, 0, y, ENTRY+1, key);
    }
    if (got != EOF || ferror(stdin)) return 1;
    return 0;
}
