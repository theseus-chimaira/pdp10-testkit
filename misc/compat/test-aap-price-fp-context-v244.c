/* Current normalized Type 166 rounded AC/memory/both-result instructions.
 * No immediate or long-result opcodes, and no unnormalized
 * narrow conversion operands. Compare independent arithmetic,
 * normalization state, complete fetch schedule, all fast ACs
 * and next PC. The two fixed mul/div tails come from the old
 * direct/indexed/indirect component table, checked by the driver. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "pdp6-fp-addsub-price-v1.h"
#ifndef FP244_PREDICT_ONLY
static void observe(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe
#define PRICE_ROUND_NO_MAIN
#include "test-aap-price-round-v1.c"
#undef PRICE_ROUND_NO_MAIN
#undef PRICE_PULSE_HOOK

static uint64_t entry_ar, entry_mq, execute, align, normal, finish;
static unsigned int exponent, entries, done, fat_seen, et_seen;

static void observe(const char *n, uint64_t t)
{
    if (!strcmp(n,"it0") && !fetches) entries=done=fat_seen=et_seen=0;
    if (!strcmp(n,"et0")) { execute=t; ++et_seen; }
    if (!strcmp(n,"fat0")) { align=t; ++fat_seen; }
    if (!strcmp(n,"nrt01_dly") && !current->nrf3) {
        entry_ar=current->c.ar; entry_mq=current->c.mq;
        exponent=current->sc; normal=t; ++entries;
    }
    if (!strcmp(n,"nrt6")) { finish=t; ++done; }
}
#endif

static uint64_t fp_fetch232(uint64_t t, unsigned int addr, uint64_t *ready)
{
    if (addr<16) return t+380;
    t+=50; if(t<*ready) t=*ready;
    *ready=t+4700;
    return t+2700;
}

#ifdef FP244_PREDICT_ONLY
int main(void)
#else
int threadmain(int argc, char **argv)
#endif
{
    unsigned int key,op,ac,x,ind,y,ea,ptr,tail,mode;
    unsigned long long av,bv,xv;
    uint64_t a,b,index,t,ready,expected;
    struct fp6_price p;
    struct fp6_addsub_price add;
    int got;
#ifndef FP244_PREDICT_ONLY
    unsigned int i;
    word value;
    (void)argc; (void)argv; debugfp=stderr;
#endif
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while((got=scanf("%u %o %u %u %u %o %o %o %llo %llo %llo %u",
                     &key,&op,&ac,&x,&ind,&y,&ea,&ptr,&av,&bv,&xv,&tail))==12) {
        a=av; b=bv; index=xv;
        assert(ac<16 && x<16 && ind<=1 && (!x || x!=ac || index==a));
        assert(((y+(x?index:0))&0777777)==(ind?ptr:ea));
        assert(a<=FP6_WORD && b<=FP6_WORD && index<=FP6_WORD);
        assert(ea<040000 && ea!=01000 && ea!=01001);
        assert(ea!=ac || b==a); assert(!x || ea!=x || b==index);
        assert(!ind || (ptr<040000 && ptr!=ac && ptr!=x && ptr!=ea && ptr!=01000 && ptr!=01001));
        mode=op&3;assert(mode==0 || mode>=2);
        t=3150; ready=4950;
        if(x) t+=645+pdp6_div_carry(y,index);
        if(ind)t=fp_fetch232(t,ptr,&ready)+200;
        t=fp_fetch232(t,ac,&ready)+100;
        t=fp_fetch232(t,ea,&ready)+1;
        if(op<0160) {
            assert(tail==(mode==0?521:1));
            assert(fp6_addsub(a,b,op>=0150,1,&add));
            p=add.fp;
            expected=t+add.preparation_ticks+p.arithmetic_ticks+p.normal_ticks+tail;
        } else {
            assert((op&~3)==0164 || (op&~3)==0174);
            assert(tail==(op<0170?5851:5551)+(mode==0?520:0));
            assert(fp6_muldiv(a,b,op>=0170,1,&p));
            expected=t+tail+p.arithmetic_ticks+p.normal_ticks;
        }
        if(mode>=2) {
            if(ea<16)expected+=420;
            else {expected+=50;if(expected<ready)expected=ready;expected+=700;}
            if(mode==3)expected+=520;
        }
#ifdef FP244_PREDICT_ONLY
        printf("fp-context-v244\t%03o\t%u\t0\t%llu\n",op,key,(unsigned long long)expected);
#else
        /* One physical cell per fast AC, including the EA and
         * index aliases. AC+1 is guarded, not implicitly clobbered. */
        for(i=0;i<16;++i) {
            value=(012345670123ULL+i*010203)&FW;
            if(i==ac)value=a;
            else if(i==ea)value=b;
            else if(x && i==x)value=index;
            else if(ind && i==ptr)value=ea;
            cell(i,value,((mode>=2 && i==ea) || (mode!=2 && i==ac))?p.result:value,FW);
        }
        if(ea>=16)cell(ea,b,mode>=2?p.result:b,FW);
        if(ind && ptr>=16)cell(ptr,ea,ea,FW);
        probe("fp-context-v244",op,ac,x,ind,y,ENTRY+1,key);
        if(entries!=1 || done!=1 || entry_ar!=p.entry_ar || entry_mq!=p.entry_mq ||
           exponent!=(unsigned)p.entry_exp || finish-normal!=p.normal_ticks ||
           second-first!=expected || (op<0160 && (et_seen!=1 || fat_seen!=1 ||
           execute-first!=t || align-execute!=add.preparation_ticks ||
           normal-align!=p.arithmetic_ticks))) {
            fprintf(stderr,"FP %03o key %u: a=%012llo b=%012llo ticks %llu expected %llu; norm %llu/%u\n",
                    op,key,av,bv,(unsigned long long)(second-first),
                    (unsigned long long)expected,(unsigned long long)(finish-normal),p.normal_ticks);
            return 1;
        }
#endif
    }
    return got!=EOF || ferror(stdin);
}
