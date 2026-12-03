/* PDP-6 fixed-point multiply/divide costs. Independent Booth timing
 * oracle and signed result checks. No change to production APR. */
#include <stdint.h>
static void observe_pulse(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe_pulse
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

/* Time spent in the fixed-point arithmetic subroutine. Observe
 * only the named entrance/completion pulses; no guest reads. */
static uint64_t ar_start, ar_ticks;
static unsigned int ar_active, divide_steps, negative_remainder;
static void observe_pulse(const char *name,uint64_t clock)
{
    if (!strcmp(name,"it0") && fetches==0) {
        ar_ticks=0; ar_active=0; divide_steps=0;
        negative_remainder=0;
    }
    if (!strcmp(name,"dst14a")) ++divide_steps;
    if (!strcmp(name,"dst19")) ++negative_remainder;
    if (!strcmp(name,"ar_ast0") || !strcmp(name,"ar_ast1") ||
        !strcmp(name,"ar_negate_t0")) {
        if (!ar_active) {ar_start=clock;ar_active=1;}
    }
    if (!strcmp(name,"art3") && ar_active) {
        ar_ticks+=clock-ar_start;ar_active=0;
    }
}

/* The 35 ordinary right shifts and final correction are fixed.
 * Each Booth transition invokes an AR addition or subtraction.
 * Compute the partial sum independently of the pulse scheduler. */
static unsigned int booth_ticks(word a, word b)
{
    word p=0;
    unsigned int i,prev=0,bit,ticks=0;
    for (i=0;i<36;++i) {
        bit=(b>>i)&1;
        if (bit && !prev) {
            ticks+=365+carry_extra(p,a,1);
            p=(p-a)&FW;
        } else if (prev && !bit) {
            ticks+=165+carry_extra(p,a,0);
            p=(p+a)&FW;
        }
        prev=bit;
        p=(p>>1)|(p&F0);
    }
    return ticks;
}

/* Signed pair product without depending on a 128-bit host type.
 * Split magnitudes into base-2^18 digits; the largest intermediate
 * is below 2^37. Encode the 71-bit two's-complement result. */
static void product_pair(int64_t a,int64_t b,word *hi,word *lo)
{
    uint64_t x=a<0?(uint64_t)(-a):(uint64_t)a;
    uint64_t y=b<0?(uint64_t)(-b):(uint64_t)b;
    uint64_t t=(x&RT)*(y&RT);
    uint64_t m=(x>>18)*(y&RT)+(y>>18)*(x&RT)+(t>>18);
    uint64_t h=(x>>18)*(y>>18)+(m>>18);
    uint64_t l=((m&RT)<<18)|(t&RT);
    word p=((h<<1)|(l>>35))&FW, q=l&MAG;
    if ((a<0)!=(b<0) && (p||q)) {
        p=(~p+(q==0))&FW;
        q=(-q)&MAG;
    }
    *hi=p;
    *lo=q|(*hi&F0);
}

static void multiply_modes(void)
{
    static const int64_t vals[]={0,1,-1,3,-3,17,-17,
        0777777,-0777777,010000000,-010000000,
        0123456701234LL,-0123456701234LL,
        0252525252525LL,-0252525252525LL,
        0377777777777LL,-0377777777777LL};
    unsigned int group,mode,f,i,j,af,ea,extra,k;
    uint64_t base[4];
    int64_t a,b;
    word hi,lo,r1,r2,mem;
    for (group=0;group<2;++group)
        for (mode=0;mode<4;++mode)
            for (f=0;f<(mode==1?1U:2U);++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=0;j<sizeof vals/sizeof vals[0];++j) {
                        a=vals[i];b=vals[j];
                        if (mode==1 && (b<0||b>RT)) continue;
                        product_pair(a,b,&hi,&lo);
                        if (!group && hi!=(lo&F0?FW:0)) continue;
                        if (!group) hi=lo;
                        ea=mode==1?(unsigned int)b:f?DATA:3;
                        r1=mode==2?encoded(a):hi;
                        r2=mode==2||!group?012345:lo;
                        mem=mode>=2?hi:encoded(b);
                        k=i*32+j;
                        for (af=0;af<4;++af) {
                            cell(1,encoded(a),r1,FW);
                            cell(2,012345,r2,FW);
                            if (mode!=1) {
                                cell(ea,encoded(b),mem,FW);
                                if (group && mode>=2)
                                    cell(ea+1,0654321,0654321,FW);
                            }
                            addressed(mode==1?"booth-immediate":
                                      f?"booth-core":"booth-ac",
                                      0220+group*4+mode,1,ea,af,k);
                            extra=booth_ticks(encoded(a),encoded(b));
                            if (mode==1&&af==1)
                                extra+=carry_extra((ea-1)&RT,1,0);
                            if (!k) {
                                base[af]=second-first-extra;
                                fprintf(stderr,"%03o\t%s\t%u\t%llu\tbooth\n",
                                        0220+group*4+mode,
                                        mode==1?"immediate":f?"core":"ac",af,
                                        (unsigned long long)base[af]);
                            }
                            if (second-first!=base[af]+extra) {
                                fprintf(stderr,"Booth price mismatch %03o form %u sample %u: expected %llu got %llu\n",
                                        0220+group*4+mode,af,k,
                                        (unsigned long long)(base[af]+extra),
                                        (unsigned long long)(second-first));
                                exit(1);
                            }
                        }
                    }
}

static void divide_modes(void)
{
    static const int64_t vals[]={0,1,-1,3,-3,17,-17,
                              0777777,-0777777,010000000,-010000000};
    unsigned int group,mode,f,i,j,af,ea,extra,k;
    uint64_t base[4];
    int64_t q,r,b,n;
    word h,l,oh,ol;
    for (group=0;group<2;++group)
        for (mode=0;mode<4;++mode)
            for (f=0;f<(mode==1?1U:2U);++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=1;j<sizeof vals/sizeof vals[0];++j) {
                        q=vals[i];b=vals[j];
                        if (mode==1 && (b<0 || b>RT)) continue;
                        r=(q==0||b==1||b==-1)?0:((q<0)==(b<0)?1:-1);
                        n=q*b+r;
                        if (!group&&(n<-(int64_t)F0||n>=(int64_t)F0)) continue;
                        if (group) signed_pair(n,&h,&l);
                        else {h=encoded(n);l=012345;}
                        oh=encoded(q);ol=encoded(r);
                        ea=mode==1?(unsigned int)b:f?DATA:3;
                        k=i*16+j;
                        for (af=0;af<4;++af) {
                            cell(1,h,mode==2?h:oh,FW);
                            cell(2,l,mode==2?l:ol,FW);
                            if (mode!=1) {
                                cell(ea,encoded(b),mode>=2?oh:encoded(b),FW);
                                cell(ea+1,0654321,0654321,FW);
                            }
                            addressed(mode==1?"divide-immediate":
                                      f?"divide-core":"divide-ac",
                                      0230+group*4+mode,1,ea,af,k);
                            if (divide_steps!=36 || ar_active) {
                                fprintf(stderr,"unexpected division path\n");
                                exit(1);
                            }
                            /* Arithmetic pulse intervals include the
                             * indexed EA add when present. Its full
                             * baseline duration is already included
                             * in ar_ticks, not in the fixed part. */
                            extra=50*negative_remainder;
                            if (group && n<0) extra+=400;
                            if (i==0 && j==1) {
                                base[af]=second-first-ar_ticks-extra;
                                fprintf(stderr,"%03o\t%s\t%u\t%llu\tdivide-pulse\n",
                                        0230+group*4+mode,
                                        mode==1?"immediate":f?"core":"ac",af,
                                        (unsigned long long)base[af]);
                            }
                            if (second-first!=base[af]+ar_ticks+extra) {
                                fprintf(stderr,"divide residual %03o af %u k %u: n=%lld b=%lld ticks=%llu ar=%llu residual=%lld base=%llu negrem=%u\n",
                                        0230+group*4+mode,af,k,(long long)n,(long long)b,
                                        (unsigned long long)(second-first),
                                        (unsigned long long)ar_ticks,
                                        (long long)(second-first-ar_ticks-extra),
                                        (unsigned long long)base[af],
                                        negative_remainder);
                                exit(1);
                            }
                        }
                    }
}

#ifndef PRICE_MULDIV_NO_MAIN
int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;
    debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    fputs("opcode_octal\toperand\taddress_form\tbase_ticks\tvariable_rule\n",stderr);
    multiply_modes();
    divide_modes();
    return 0;
}
#endif
