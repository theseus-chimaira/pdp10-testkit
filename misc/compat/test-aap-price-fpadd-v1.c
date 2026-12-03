/* Independent Type 166 floating ADD/SUB result, stage and price
 * regression. Use historical normalization, not host rounding. */
#include "pdp6-fp-addsub-price-v1.h"
#include <stdio.h>
#include <stdlib.h>
#ifdef FPADD_PREDICT_ONLY
/* Standalone host reference, with no simulator code or trace input. */
typedef uint64_t word;
#define FW FP6_WORD
#define RT UINT64_C(0777777)
#define DATA 01200
#define OUTPTR 01260
#else
static void observe(const char *,uint64_t);
#define PRICE_PULSE_HOOK observe
#define PRICE_ROUND_NO_MAIN
#include "test-aap-price-round-v1.c"
#undef PRICE_ROUND_NO_MAIN

static uint64_t ar,mq,execute,align,normal,finish;
static unsigned int exponent,entries,done,fat_seen,et_seen;

static void observe(const char *n,uint64_t t)
{
    if (!strcmp(n,"it0")&&!fetches) entries=done=fat_seen=et_seen=0;
    if (!strcmp(n,"et0")) {execute=t;++et_seen;}
    if (!strcmp(n,"fat0")) {align=t;++fat_seen;}
    if (!strcmp(n,"nrt01_dly")&&!current->nrf3) {
        ar=current->c.ar;mq=current->c.mq;exponent=current->sc;
        normal=t;++entries;
    }
    if (!strcmp(n,"nrt6")) {finish=t;++done;}
}
#endif

/* Independent result word construction. Fraction magnitude is
 * in [2^26,2^27); negate the full encoded floating word. */
static word input(unsigned int e,word magnitude,unsigned int sign)
{
    word w=((word)e<<27)|magnitude;
    return sign?(-w)&FW:w;
}

/* Model the finite nominal single-core-bank request schedule.
 * The fixed outer EA fixtures are shared with addressed().
 * Initial core instruction fetch accepted at tick 250. */
static uint64_t fetch(uint64_t t,unsigned int addr,uint64_t *ready)
{
    if (addr<16) return t+380;
    t+=50;if (t<*ready) t=*ready;
    *ready=t+4700;
    return t+2700;
}

static uint64_t execute_ticks(unsigned int ea,unsigned int af,uint64_t *ready)
{
    uint64_t t=3150;
    unsigned int target=af&2?OUTPTR:ea;
    *ready=4950;
    if (af&1) t+=645+pdp6_div_carry((target-1)&RT,1);
    if (af&2) t=fetch(t,OUTPTR,ready)+200;
    t=fetch(t,1,ready)+100;
    return fetch(t,ea,ready)+1;
}

static void sample(unsigned int op,unsigned int f,unsigned int af,
                   unsigned int key,word a,word b,
                   const struct fp6_addsub_price *p)
{
    unsigned int mode=op&3,ea=f?DATA:3;
    uint64_t ready,t=execute_ticks(ea,af,&ready),expected;
    const struct fp6_price *q=&p->fp;
    expected=t+p->preparation_ticks+q->arithmetic_ticks+q->normal_ticks+1;
    /* Floating memory results use a separate write request, not
     * the integer read-modify-write second call. */
    if (mode>=2) {
        if (ea<16) expected+=420;
        else {
            expected+=50;
            if (expected<ready) expected=ready;
            expected+=700;
        }
    }
    if (mode!=2) expected+=520;
#ifdef FPADD_PREDICT_ONLY
    (void)a;(void)b;
    printf("%s\t%03o\t%u\t0\t%llu\n",f?"fpadd-core":"fpadd-ac",
           op,4*key+af,(unsigned long long)expected);
#else
    cell(1,a,mode==2?a:q->result,FW);
    cell(ea,b,mode>=2?q->result:b,FW);
    addressed(f?"fpadd-core":"fpadd-ac",op,1,ea,af,key);
    if (entries!=1||done!=1||fat_seen!=1||et_seen!=1||
        ar!=q->entry_ar||mq!=q->entry_mq||exponent!=(unsigned)q->entry_exp||
        execute-first!=t||align-execute!=p->preparation_ticks||
        normal-align!=q->arithmetic_ticks||finish-normal!=q->normal_ticks||
        second-first!=expected) {
        fprintf(stderr,"FPADD %03o key %u form %u: a=%012llo b=%012llo\n",
                op,key,af,(unsigned long long)a,(unsigned long long)b);
        fprintf(stderr,"entry %012llo/%012llo/%03o expected %012llo/%012llo/%03o\n",
                (unsigned long long)ar,(unsigned long long)mq,exponent,
                (unsigned long long)q->entry_ar,(unsigned long long)q->entry_mq,q->entry_exp);
        fprintf(stderr,"stage execute/prep/arith/norm/total %llu/%llu/%llu/%llu/%llu expected %llu/%u/%u/%u/%llu\n",
                (unsigned long long)(execute-first),(unsigned long long)(align-execute),
                (unsigned long long)(normal-align),(unsigned long long)(finish-normal),
                (unsigned long long)(second-first),(unsigned long long)t,p->preparation_ticks,
                q->arithmetic_ticks,q->normal_ticks,(unsigned long long)expected);
        exit(1);
    }
#endif
}

#ifdef FPADD_PREDICT_ONLY
int main(void)
#else
int threadmain(int argc,char **argv)
#endif
{
    static const unsigned int gaps[]={0,1,2,3,7,8,15,16,25,26,27,28,
        34,35,36,37,61,62,63,64,65,66,100,125,190,250};
    static const word fractions[]={FP6_HALF,FP6_HALF+1,FP6_HALF+2,
        FP6_HALF+3,FP6_HALF+017777,FP6_UNIT-1,FP6_UNIT-2,
        0523456701ULL,0747252525ULL};
    unsigned int op,g,k,sign,order,f,af,e1,e2,key,n=0;
    word a,b,m1,m2;
    struct fp6_addsub_price p;
#ifndef FPADD_PREDICT_ONLY
    (void)argc;(void)argv;debugfp=stderr;
#endif
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    for (op=0140;op<0160;++op) {
        if ((op&3)==1) continue;
        for (g=0;g<sizeof gaps/sizeof gaps[0];++g)
            for (k=0;k<sizeof fractions/sizeof fractions[0];++k)
                for (sign=0;sign<4;++sign)
                    for (order=0;order<2;++order) {
                        e1=252-gaps[g];e2=252;
                        m1=fractions[k];m2=fractions[(k+g)%9];
                        if (order) {unsigned int e=e1;e1=e2;e2=e;}
                        a=input(e1,m1,sign&1);b=input(e2,m2,sign&2);
                        if (!fp6_addsub(a,b,!!(op&010),!!(op&4),&p)) {
                            fprintf(stderr,"FPADD input outside reference domain %03o %u %u %u %u\n",
                                    op,g,k,sign,order);return 1;
                        }
                        key=(((g*9+k)*4+sign)*2+order);
                        for (f=0;f<2;++f)
                            for (af=0;af<4;++af) {
                                /* Full address matrix at each critical gap,
                                 * with deterministic rotation of the rest. */
                                if (k!=0&&k!=5&&af!=(k+g)%4) continue;
                                sample(op,f,af,key,a,b,&p);++n;
                            }
                    }
    }
    /* Sweep every representable nonexceptional exponent separation
     * with both operand orders and signs. Limit this extra matrix
     * to the four accumulator-result opcodes. */
    for (op=0140;op<0160;op+=4) {
        for (g=0;g<=254;++g)
            for (sign=0;sign<4;++sign)
                for (order=0;order<2;++order) {
                    e1=254-g;e2=254;
                    if (order) {unsigned int e=e1;e1=e2;e2=e;}
                    a=input(e1,FP6_HALF+1,sign&1);
                    b=input(e2,FP6_HALF+3,sign&2);
                    if (!fp6_addsub(a,b,!!(op&010),!!(op&4),&p))
                        return 1;
                    key=10000+(g*4+sign)*2+order;
                    sample(op,g&1,g%4,key,a,b,&p);++n;
                }
    }
    /* Equal-exponent near cancellation, one-bit differences at
     * every fraction position. Exercise each destination form. */
    for (op=0140;op<0160;++op) {
        if ((op&3)==1) continue;
        for (k=0;k<26;++k)
            for (sign=0;sign<4;++sign)
                for (order=0;order<2;++order) {
                    m1=FP6_HALF;m2=FP6_HALF+((word)1<<k);
                    if (order) {word m=m1;m1=m2;m2=m;}
                    a=input(100,m1,sign&1);b=input(100,m2,sign&2);
                    if (!fp6_addsub(a,b,!!(op&010),!!(op&4),&p))
                        return 1;
                    key=20000+(k*4+sign)*2+order;
                    sample(op,k&1,k%4,key,a,b,&p);++n;
                }
    }
#ifndef FPADD_PREDICT_ONLY
    fprintf(stderr,"FPADD %u samples PASS\n",n);
#endif
    return 0;
}
