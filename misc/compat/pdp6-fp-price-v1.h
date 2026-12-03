#ifndef PDP6_FP_PRICE_V1_H
#define PDP6_FP_PRICE_V1_H

/* Type 166 floating multiply/divide and normalize-return reference.
 * DEC F-67, volume 2, figures 4-10, 4-11, 4-12, 6-7 and 6-27.
 * Not IEEE rounding: the historical processor retains MQ while
 * rounding AR and re-normalizing. Only ordinary nonzero normalized
 * input operands and nonexceptional exponents are admitted. */
#include <stdint.h>
#include "pdp6-divide-price-v1.h"

#define FP6_SIGN (UINT64_C(1)<<35)
#define FP6_WORD ((FP6_SIGN<<1)-1)
#define FP6_LOW  (FP6_SIGN-1)
#define FP6_UNIT (UINT64_C(1)<<27)
#define FP6_FRAC (FP6_UNIT-1)
#define FP6_HALF (FP6_UNIT>>1)

struct fp6_price {
    uint64_t entry_ar,entry_mq;
    int entry_exp;
    uint64_t result;
    unsigned int normal_ticks, arithmetic_ticks, left_shifts, rounded;
};

static int fp6_unpack(uint64_t w,int *exp,int64_t *mantissa)
{
    if (w&~FP6_WORD || !w) return 0;
    *exp=(int)((w>>27)&255);
    *mantissa=(int64_t)(w&FP6_FRAC);
    if (w&FP6_SIGN) {
        *exp=255-*exp;
        *mantissa-=(int64_t)FP6_UNIT;
    }
    return *mantissa>-(int64_t)FP6_UNIT &&
           (*mantissa<=-(int64_t)FP6_HALF ||
             *mantissa>=(int64_t)FP6_HALF);
}

/* Combined signed AR/MQ shifts, with MQ0 redundant. */
static void fp6_right(uint64_t *ar,uint64_t *mq)
{
    *mq=(*ar&FP6_SIGN)|((*ar&1)<<34)|((*mq&FP6_LOW)>>1);
    *ar=(*ar>>1)|(*ar&FP6_SIGN);
}

static int fp6_normalize(struct fp6_price *out,int round)
{
    uint64_t ar=out->entry_ar,mq=out->entry_mq,t;
    int e=out->entry_exp;
    unsigned int n=0,cost=0,rounded=0;
    for (;;) {
        /* NRT0.1 -> NRT6 zero test only considers AR and MQ1. */
        if (!ar && !(mq&(FP6_SIGN>>1))) break;
        cost+=100;
        /* AR=FP HALF is a special fraction test, independent of AR0.
         * Otherwise AR9 must differ from AR0. */
        while ((ar&FP6_FRAC)!=FP6_HALF &&
               !!(ar&FP6_HALF)==!!(ar&FP6_SIGN)) {
            if (++n>71) return 0;
            ar=((ar<<1)&FP6_LOW)|(ar&FP6_SIGN)|((mq>>34)&1);
            mq=((mq<<1)&FP6_LOW)|(ar&FP6_SIGN);
            --e;cost+=150;
        }
        if (e<0 || e>255) return 0;
        cost+=100;
        if (!round || rounded || !(mq&(FP6_SIGN>>1))) {
            ar=(ar&FP6_SIGN)|(ar&FP6_FRAC)|
                ((uint64_t)(ar&FP6_SIGN?255-e:e)<<27);
            break;
        }
        /* NRT5 AR+1. Retain the low word; do not erase the guard bit.
         * NRT5A returns to the combined right shift and normalizes
         * again with NRF3 set (no second rounding). */
        t=ar;
        {
            unsigned int trailing=0,delay;
            while (t&1) {++trailing;t>>=1;}
            delay=50+20*trailing;
            cost+=delay>65?delay:65;
        }
        ar=(ar+1)&FP6_WORD;
        rounded=1;
        fp6_right(&ar,&mq);
        ++e;cost+=300;
    }
    out->result=ar;
    out->normal_ticks=cost;
    out->left_shifts=n;
    out->rounded=rounded;
    return 1;
}

/* 27 right shifts, with transitions tested at the initial bit
 * and after each shift. The 28th bit is the sign extension. */
static unsigned int fp6_booth(uint64_t a,uint64_t b)
{
    uint64_t p=0;
    unsigned int i,previous=0,bit,ticks=0;
    for (i=0;i<28;++i) {
        bit=(b>>i)&1;
        if (bit!=previous) p=pdp6_div_step(p,a,bit,&ticks);
        previous=bit;
        p=(p>>1)|(p&FP6_SIGN);
    }
    return ticks;
}

/* Model the 30-step floating non-restoring division path. Unlike
 * integer division, DST16 preserves the remainder's sign. Check
 * the resulting quotient/remainder against the exact rational
 * construction, independently of the pulse simulator. */
static int fp6_div_ar(int64_t x,int64_t y,uint64_t q,uint64_t r,
                      unsigned int *cost)
{
    uint64_t ar=(uint64_t)x&FP6_WORD,b=(uint64_t)y&FP6_WORD,mq,old;
    unsigned int i,ticks=0;
    if (x<0) ar=pdp6_div_negate(ar,&ticks);
    mq=(ar&1)<<35;
    ar=(ar>>1)|(ar&FP6_SIGN);
    ar=pdp6_div_step(ar,b,y>=0,&ticks);
    if (!(ar&FP6_SIGN)) return 0;
    for (i=0;i<30;++i) {
        old=ar;
        ar=((ar<<1)&FP6_WORD)|(mq>>35);
        mq=((mq<<1)&FP6_WORD)|!(old&FP6_SIGN);
        if (i!=29) ar=pdp6_div_step(ar,b,!!(mq&1)!=(y<0),&ticks);
    }
    ar=(ar>>1)|(ar&FP6_SIGN);
    if (ar&FP6_SIGN) ar=pdp6_div_step(ar,b,y<0,&ticks);
    if (x<0) ar=pdp6_div_negate(ar,&ticks);
    if ((x<0)!=(y<0)) mq=pdp6_div_negate(mq,&ticks);
    if (ar!=r||mq!=q) return 0;
    *cost=ticks+(x<0?50:0);
    return 1;
}

static int fp6_muldiv(uint64_t a,uint64_t b,int divide,int round,
                      struct fp6_price *out)
{
    int e,f;
    int64_t x,y,p,q,r;
    uint64_t n,d;
    if (!fp6_unpack(a,&e,&x)||!fp6_unpack(b,&f,&y)) return 0;
    if (divide) {
        /* FDT0A selects 30 divide shifts. The final quotient has
         * 28 fractional bits, chopped toward zero. DST21A leaves
         * the signed remainder in the low register. FDT1 and NRT0
         * each shift the combined registers right once. */
        n=(uint64_t)(x<0?-x:x)<<28;
        d=(uint64_t)(y<0?-y:y);
        q=(int64_t)(n/d);
        r=(int64_t)(n%d);
        if ((x<0)!=(y<0)) q=-q;
        if (x<0) r=-r;
        out->entry_ar=(uint64_t)q&FP6_WORD;
        out->entry_mq=(uint64_t)r&FP6_WORD;
        if (!fp6_div_ar(x,y,out->entry_ar,out->entry_mq,
                        &out->arithmetic_ticks)) return 0;
        fp6_right(&out->entry_ar,&out->entry_mq);
        fp6_right(&out->entry_ar,&out->entry_mq);
        out->entry_exp=e-f+129;
    } else {
        /* FMT0A selects the 27-bit multiply sequence. The low
         * eight positions retain the sign-extension bits of E. */
        p=x*y;
        q=p/(int64_t)FP6_UNIT;
        if (p<0 && p%(int64_t)FP6_UNIT) --q;
        out->entry_ar=(uint64_t)q&FP6_WORD;
        out->entry_mq=(((uint64_t)p&FP6_FRAC)<<8)|
            (p<0?FP6_SIGN:0)|(y<0?255:0);
        out->entry_exp=e+f-128;
        out->arithmetic_ticks=fp6_booth((uint64_t)x&FP6_WORD,
                                       (uint64_t)y&FP6_WORD);
    }
    if (out->entry_exp<0||out->entry_exp>255) return 0;
    return fp6_normalize(out,round);
}
#endif
