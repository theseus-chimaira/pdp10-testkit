/* Static IMULB and DIVM successful operand contexts. The host driver supplies
 * independently calculated integer results; arithmetic price is
 * predicted before the isolated IT0 measurement. */
#include "pdp6-divide-price-v1.h"
#define PRICE_MULDIV_NO_MAIN
#include "test-aap-price-muldiv-v1.c"
#undef PRICE_MULDIV_NO_MAIN

int threadmain(int argc, char **argv)
{
    unsigned int key, op, ac, x, ind, y, ea, ptr, base, low, j;
    unsigned long long hv, lv, bv, xv, qv, rv;
    word h, l, b, index, q, r, before, after;
    struct pdp6_div_price prediction;
    uint64_t ticks;
    int got, divide, pair, immediate;
    (void)argc;
    (void)argv;
    debugfp = stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got = scanf("%u %o %u %u %u %o %o %o %u %llo %llo %llo %llo %llo %llo",
                        &key, &op, &ac, &x, &ind, &y, &ea, &ptr, &base,
                        &hv, &lv, &bv, &xv, &qv, &rv)) == 15) {
        h = hv; l = lv; b = bv; index = xv; q = qv; r = rv;
        low = (ac + 1) & 15;
        divide = op >= 0230;
        pair = op == 0224 || op == 0225 || op == 0234 || op == 0235;
        immediate = (op & 3) == 1;
        assert(op == 0221 || op == 0223 || pair || op == 0236);
        assert(ac<16 && x<16 && !ind && (immediate || ea<040000));
        assert(!immediate || b==ea);
        assert(((y+(x?index:0))&RT)==(ind?ptr:ea));
        assert(immediate || ea!=ac || b==h);
        assert(immediate || ea!=low || b==l);
        assert(!x || x!=ac || index==h);
        assert(!x || x!=low || index==l);
        assert(immediate || !x || x!=ea || index==b);
        assert(!ind || (ptr<040000 && ptr!=ac && ptr!=low && ptr!=x && ptr!=ea));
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
        for(j=0;j<16;++j) {
            before=(012345670123ULL+j*010203)&FW;
            if(j==ac)before=h;
            else if(j==low)before=l;
            else if(!immediate && j==ea)before=b;
            else if(x&&j==x)before=index;
            else if(ind&&j==ptr)before=ea;
            after=before;
            if (j==ac && op!=0236) after=q;
            if (j==low && pair) after=r;
            if (j==ea && (op==0223 || op==0236)) after=q;
            cell(j,before,after,FW);
        }
        if(!immediate && ea>=16)cell(ea,b,(op==0223 || op==0236)?q:b,FW);
        if(ind&&ptr>=16)cell(ptr,ea,ea,FW);
        probe("static-muldiv-v242",op,ac,x,ind,y,ENTRY+1,key);
        if (second-first != ticks || (divide && divide_steps != 36)) {
            fprintf(stderr,"timing/path mismatch key %u op %03o predicted %llu measured %llu steps %u\n",key,op,(unsigned long long)ticks,(unsigned long long)(second-first),divide_steps);
            return 1;
        }
    }
    if (got != EOF || ferror(stdin)) return 1;
    return 0;
}
