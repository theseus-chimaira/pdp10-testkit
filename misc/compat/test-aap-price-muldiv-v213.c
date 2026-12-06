/* Exact emitted AC/X multiply/divide forms. The host driver supplies
 * independently calculated integer results; arithmetic price is
 * predicted before the isolated IT0 measurement. */
#include "pdp6-divide-price-v1.h"
#define PRICE_MULDIV_NO_MAIN
#include "test-aap-price-muldiv-v1.c"
#undef PRICE_MULDIV_NO_MAIN

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, y, ea, base, low, n, j, address[4];
    unsigned long long hv, lv, bv, xv, qv, rv;
    word h, l, b, index, q, r, before[4], after;
    struct pdp6_div_price prediction;
    uint64_t ticks;
    int got, divide, pair, immediate;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %o %o %u %llo %llo %llo %llo %llo %llo",
                        &key, &op, &ac, &x, &y, &ea, &base,
                        &hv, &lv, &bv, &xv, &qv, &rv)) == 13) {
        h = hv; l = lv; b = bv; index = xv; q = qv; r = rv;
        low = (ac + 1) & 15;
        divide = op >= 0230;
        pair = divide || op >= 0224;
        immediate = (op & 3) == 1;
        assert(ac < 16 && x < 16);
        assert(((y + (x ? index : 0)) & RT) == ea);
        assert(!immediate || b == ea);
        assert(immediate || ea != ac || b == h);
        assert(immediate || ea != low || b == l);
        assert(!x || x != ac || index == h);
        assert(!x || x != low || index == l);
        assert(immediate || !x || x != ea || index == b);
        if (divide) {
            if (!pdp6_div_predict(h,l,b,op >= 0234,&prediction) ||
                prediction.quotient != q || prediction.remainder != r) {
                fprintf(stderr,"division model/result mismatch key %u h %012llo l %012llo b %012llo q %012llo r %012llo\n", key,hv,lv,bv,qv,rv);
                return 1;
            }
            ticks = base + prediction.ar_ticks + prediction.sign_ticks;
        } else {
            ticks = base + booth_ticks(h,b);
        }
        n = 0;
        address[n] = ac; before[n++] = h;
        address[n] = low; before[n++] = l;
        if (!immediate && ea != ac && ea != low) { address[n] = ea; before[n++] = b; }
        if (x && x != ac && x != low && (immediate || x != ea)) { address[n] = x; before[n++] = index; }
        for (j = 0; j < n; ++j) {
            after = before[j];
            if (address[j] == ac) after = q;
            if (pair && address[j] == low) after = r;
            cell(address[j], before[j], after, FW);
        }
        probe("muldiv-v213",op,ac,x,0,y,ENTRY+1,key);
        if (second-first != ticks || (divide && divide_steps != 36)) {
            fprintf(stderr,"timing/path mismatch key %u op %03o predicted %llu measured %llu steps %u\n",key,op,(unsigned long long)ticks,(unsigned long long)(second-first),divide_steps);
            return 1;
        }
    }
    if (got != EOF || ferror(stdin)) return 1;
    return 0;
}
