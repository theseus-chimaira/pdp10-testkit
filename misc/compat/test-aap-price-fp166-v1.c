/* Independent Type 166 multiply/divide result and normalization
 * cost checks. Mathematical rounding remains a diagnostic only. */
#include "pdp6-fp-price-v1.h"
static void observe(const char *,uint64_t);
#define PRICE_PULSE_HOOK observe
#define PRICE_ROUND_NO_MAIN
#include "test-aap-price-round-v1.c"
#undef PRICE_ROUND_NO_MAIN

static uint64_t ar,mq,start,finish;
static unsigned int exponent,entries,done;
static void observe(const char *n,uint64_t t)
{
    if (!strcmp(n,"it0")&&!fetches) entries=done=0;
    if (!strcmp(n,"nrt01_dly")&&!current->nrf3) {
        ar=current->c.ar;mq=current->c.mq;exponent=current->sc;
        start=t;++entries;
    }
    if (!strcmp(n,"nrt6")) {finish=t;++done;}
}

int threadmain(int argc,char **argv)
{
    static const int64_t vals[]={1,3,7,17,1048576,1048577,1048579,
        1572865,2097151,4194303,67108863,134217727};
    const uint64_t scale=UINT64_C(1)<<20;
    unsigned int group,mode,f,i,j,sign,af,ea,key,n=0,diffs=0;
    int64_t a,b,num;
    uint64_t den;
    word aw,bw,r;
    struct fp6_price p;
    uint64_t fixed[4];
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    fputs("opcode_octal\toperand\taddress_form\tbase_ticks\tvariable_rule\n",stderr);
    for (group=2;group<4;++group)
        for (mode=0;mode<8;++mode) {
            if ((mode&3)==1) continue;
            for (f=0;f<2;++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=0;j<sizeof vals/sizeof vals[0];++j)
                        for (sign=0;sign<4;++sign) {
                            a=sign&1?-vals[i]:vals[i];
                            b=sign&2?-vals[j]:vals[j];
                            assert(fp_round(a,scale,1,&aw)&&fp_round(b,scale,1,&bw));
                            if (!fp6_muldiv(aw,bw,group==3,!!(mode&4),&p)) abort();
                            if (group==2) {num=a*b;den=scale*scale;}
                            else {num=b<0?-a:a;den=b<0?-b:b;}
                            if (fp_round(num,den,!!(mode&4),&r)&&r!=p.result)
                                ++diffs;
                            ea=f?DATA:3;key=(i*16+j)*4+sign;
                            for (af=0;af<4;++af) {
                                cell(1,aw,(mode&3)==2?aw:p.result,FW);
                                cell(ea,bw,(mode&3)>=2?p.result:bw,FW);
                                addressed(f?"fp166-core":"fp166-ac",
                                          0140+group*8+mode,1,ea,af,key);
                                if (entries!=1||done!=1||ar!=p.entry_ar||
                                    mq!=p.entry_mq||exponent!=(unsigned)p.entry_exp||
                                    finish-start!=p.normal_ticks) {
                                    fprintf(stderr,"FP166 %03o key %u: entry %012llo/%012llo/%03o expected %012llo/%012llo/%03o ticks %llu expected %u\n",
                                        0140+group*8+mode,key,
                                        (unsigned long long)ar,(unsigned long long)mq,exponent,
                                        (unsigned long long)p.entry_ar,
                                        (unsigned long long)p.entry_mq,p.entry_exp,
                                        (unsigned long long)(finish-start),p.normal_ticks);
                                    exit(1);
                                }
                                {
                                    uint64_t variable=p.arithmetic_ticks+p.normal_ticks;
                                    if (second-first<variable) abort();
                                    if (!key) {
                                        fixed[af]=second-first-variable;
                                        fprintf(stderr,"%03o\t%s\t%u\t%llu\t%s\n",
                                                0140+group*8+mode,f?"core":"ac",af,
                                                (unsigned long long)fixed[af],
                                                group==2?"fp166-booth-norm":"fp166-divide-norm");
                                    }
                                    if (second-first!=fixed[af]+variable) {
                                        fprintf(stderr,"FP166 full timing mismatch\n");
                                        exit(1);
                                    }
                                }
                                ++n;
                            }
                        }
        }
    fprintf(stderr,"FP166 %u samples PASS; mathematical discrepancies %u (before outer addressing replication)\n",n,diffs);
    return 0;
}
