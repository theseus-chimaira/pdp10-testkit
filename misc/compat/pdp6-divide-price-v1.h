#ifndef PDP6_DIVIDE_PRICE_V1_H
#define PDP6_DIVIDE_PRICE_V1_H

/* Operand-only model of the Type 166 non-restoring division path.
 * Units are nominal logical ticks. The result excludes the fixed
 * instruction path, EA addition, and 50/400 tick sign setup terms.
 * Requires ordinary successful division, a canonical signed pair
 * for DIV, and excludes the Type 166 IDIV minimum-value corner.
 * This is a host-side reference, not guest code. */
#include <stdint.h>

#define PDP6_DIV_SIGN (UINT64_C(1)<<35)
#define PDP6_DIV_MAG (PDP6_DIV_SIGN-1)
#define PDP6_DIV_MASK ((PDP6_DIV_SIGN<<1)-1)

struct pdp6_div_price {
    uint64_t quotient, remainder;
    unsigned int ar_ticks, sign_ticks;
};

static unsigned int pdp6_div_carry(uint64_t a,uint64_t b)
{
    unsigned int i,run=0,longest=0;
    for (i=0;i<36;++i) {
        unsigned int x=(a>>i)&1, y=(b>>i)&1;
        if (x&&y) run=1;
        else if (x!=y&&run) ++run;
        else run=0;
        if (run>longest) longest=run;
    }
    return longest?20*longest-15:0;
}

static uint64_t pdp6_div_negate(uint64_t a,unsigned int *ticks)
{
    uint64_t x=(~a)&PDP6_DIV_MASK;
    unsigned int n=0,delay;
    while (x&1) {++n;x>>=1;}
    delay=50+20*n;
    *ticks+=100+(delay>65?delay:65);
    return (-a)&PDP6_DIV_MASK;
}

static uint64_t pdp6_div_step(uint64_t a,uint64_t b,int subtract,
                              unsigned int *ticks)
{
    *ticks+=(subtract?365:165)+
        pdp6_div_carry(subtract?(~a)&PDP6_DIV_MASK:a,b);
    return (subtract?a-b:a+b)&PDP6_DIV_MASK;
}

static int pdp6_div_predict(uint64_t h,uint64_t l,uint64_t b,
                           int double_word,struct pdp6_div_price *out)
{
    uint64_t ar=h,mq=l,old;
    unsigned int i,ticks=0;
    int negative=!!(ar&PDP6_DIV_SIGN),divisor_negative=!!(b&PDP6_DIV_SIGN);
    if ((h|l|b)&~PDP6_DIV_MASK || !b ||
        (!double_word&&h==PDP6_DIV_SIGN) ||
        (double_word&&!!(h&PDP6_DIV_SIGN)!=!!(l&PDP6_DIV_SIGN)))
        return 0;
    if (negative) {
        if (double_word) {
            mq=pdp6_div_negate(mq,&ticks);
            if (mq&PDP6_DIV_MAG) ar=(~ar)&PDP6_DIV_MASK;
            else ar=pdp6_div_negate(ar,&ticks);
        } else ar=pdp6_div_negate(ar,&ticks);
    }
    if (!double_word) {mq=ar;ar=0;}
    mq=((mq<<1)&PDP6_DIV_MASK)|!(ar&PDP6_DIV_SIGN);
    ar=pdp6_div_step(ar,b,!divisor_negative,&ticks);
    if (!(ar&PDP6_DIV_SIGN)) return 0; /* divide check */
    for (i=0;i<36;++i) {
        old=ar;
        ar=((ar<<1)&PDP6_DIV_MASK)|(mq>>35);
        mq=((mq<<1)&PDP6_DIV_MASK)|!(old&PDP6_DIV_SIGN);
        if (i!=35)
            ar=pdp6_div_step(ar,b,!!(mq&1)!=divisor_negative,&ticks);
    }
    ar=(ar>>1)|((mq&1)?0:PDP6_DIV_SIGN);
    if (ar&PDP6_DIV_SIGN) ar=pdp6_div_step(ar,b,divisor_negative,&ticks);
    if (negative) ar=pdp6_div_negate(ar,&ticks);
    if (negative!=divisor_negative) mq=pdp6_div_negate(mq,&ticks);
    out->quotient=mq;out->remainder=ar;
    out->ar_ticks=ticks;
    out->sign_ticks=negative?(double_word?450:50):0;
    return 1;
}
#endif
