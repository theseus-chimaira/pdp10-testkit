#ifndef PDP6_FP_ADDSUB_PRICE_V1_H
#define PDP6_FP_ADDSUB_PRICE_V1_H

/* Type 166 floating add/subtract through the historical FAT and
 * normalize-return paths. Reuse the independently checked carry
 * and normalization reference. No observed register or timing
 * value is an input. Ordinary normalized nonzero operands only;
 * reject exponent overflow/underflow rather than price exceptions. */
#include "pdp6-fp-price-v1.h"

struct fp6_addsub_price {
    struct fp6_price fp;
    unsigned int preparation_ticks, alignment_shifts;
    unsigned int alignment_discarded, exponent_branch_ticks;
};

static uint64_t fp6_fraction(uint64_t w)
{
    /* Remove the biased exponent, extending the fraction sign. */
    return (w&FP6_SIGN) ? (w| (FP6_WORD^FP6_FRAC)) : (w&FP6_FRAC);
}

static int fp6_addsub(uint64_t a,uint64_t b,int subtract,int round,
                      struct fp6_addsub_price *out)
{
    uint64_t ar=a,mb=b,mq=0,t;
    int ea,eb;
    int64_t ma,mb_original;
    unsigned int sc,shift,i,cost=0,prep=0;
    if (!fp6_unpack(a,&ea,&ma)||!fp6_unpack(b,&eb,&mb_original))
        return 0;
    /* FSB negates the entire encoded E operand before alignment.
     * The additional ET1/ET3 interval is 199 ticks. */
    if (subtract) {
        mb=pdp6_div_negate(b,&prep);
        ar=mb;mb=a;
        prep+=199;
    }
    /* The shift adder compares the sign-dependent exponent fields
     * using one's complement arithmetic in nine bits. Retain the
     * branch asymmetry even when the magnitude difference is zero. */
    sc=(((ar^mb)&FP6_SIGN)?(unsigned)(mb>>27):
        ((unsigned)(mb>>27)^0777));
    sc=(sc+(unsigned)(ar>>27))&0777;
    if (!!(ar&FP6_SIGN)==!!(sc&0400)) {
        t=ar;ar=mb;mb=t;
    }
    if (sc&0400) out->exponent_branch_ticks=100;
    else {
        sc=(~(sc+1))&0777;
        out->exponent_branch_ticks=300;
    }
    shift=0777-sc;
    out->alignment_shifts=0;
    out->alignment_discarded=shift>63;
    cost=600+out->exponent_branch_ticks;
    if (shift>63) ar=0;
    else {
        ar=fp6_fraction(ar);
        for (i=0;i<shift;++i) fp6_right(&ar,&mq);
        out->alignment_shifts=shift;
        cost+=200+75*shift;
    }
    /* FAT5A..FAT9 restore the larger operand's exponent. */
    eb=(int)((mb>>27)&255);
    if (mb&FP6_SIGN) eb=255-eb;
    mb=fp6_fraction(mb);
    cost+=350;
    ar=pdp6_div_step(ar,mb,0,&cost);
    /* FAT10 reaches NRT0.5. The mandatory combined right shift
     * takes 300 ticks, including both transition delays. */
    fp6_right(&ar,&mq);
    cost+=300;
    out->fp.entry_ar=ar;out->fp.entry_mq=mq;
    out->fp.entry_exp=eb+1;
    out->fp.arithmetic_ticks=cost;
    out->preparation_ticks=prep;
    if (out->fp.entry_exp>255) return 0;
    return fp6_normalize(&out->fp,round);
}
#endif
