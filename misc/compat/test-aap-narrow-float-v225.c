/* PDP-6 narrow unsigned conversion. Run the entire instruction
 * sequence with a nonzero AC0 and guards in all other fast ACs.
 * Opcode 0145 on the PDP-6 is FADRL, not FADRI. */
#include <stdint.h>
static void conversion_clock(const char *, uint64_t);
#define PRICE_PULSE_HOOK conversion_clock
#define PRICE_ROUND_NO_MAIN
#include "test-aap-price-round-v1.c"
#undef PRICE_ROUND_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int stop_fetch, stop_pc;
static uint64_t stop_tick;

static void conversion_clock(const char *n, uint64_t ticks)
{
    if (!strcmp(n,"it0") && fetches+1==stop_fetch) {
        stop_pc=current->pc;
        stop_tick=ticks;
    }
}

static uint64_t sequence(unsigned int ac, unsigned int width,
                         int pair, word input, int old)
{
    Apr *apr=(Apr *)makeapr(0,NULL);
    Mem *core=makecoremem("/dev/null",040000), *fast=makefastmem(0);
    word before[16], after[16], result, one, *code;
    unsigned int i,n=0;
    uint64_t ticks;
    assert(ac>0 && ac<15 && (width==9 || width==18));
    assert(fp_round(1,1,1,&one));
    assert(fp_round(input & (((word)1<<width)-1),1,1,&result));
    core->poweron(core); fast->poweron(fast);
    attachmem(core,0,&apr->membus,0); attachmem(fast,0,&apr->membus,-1);
    rtcchan=chancreate(sizeof(RtcMsg),20); apr_set_power(apr,1); aprcycle(apr);
    for(i=0;apr->pulse && i<10000;++i) aprcycle(apr);
    assert(!apr->pulse);
    for(i=0;i<16;++i) before[i]=(012345670123ULL+i*010203)&FW;
    before[0]=one;before[ac]=input;
    for(i=0;i<16;++i) *getmemref(&apr->membus,i,1,NULL)=before[i];
    *getmemref(&apr->membus,DATA,1,NULL)=0;
    code=getmemref(&apr->membus,ENTRY,1,NULL);
    code[n++]=ins(0405,ac,0,0,(1U<<width)-1);
    code[n++]=ins(0661,ac,0,0,0233000);
    if(old) {
        code[n++]=ins(0145,ac,0,0,0);
        if(pair) code[n++]=ins(0201,ac+1,0,0,0);
    } else if(pair) {
        code[n++]=ins(0201,ac+1,0,0,0);
        code[n++]=ins(0144,ac,0,0,ac+1);
    } else code[n++]=ins(0144,ac,0,0,DATA);
    code[n]=ins(0254,4,0,0,0);
    fetches=0;stop_fetch=n+1;stop_tick=0;current=apr;apr->pc=ENTRY;apr->run=1;
    pulse(apr,&it0,1);
    for(i=0;i<100000 && fetches<stop_fetch && apr->pulse;++i) aprcycle(apr);
    current=NULL;assert(fetches==stop_fetch && stop_pc==ENTRY+n && stop_tick>first);
    ticks=stop_tick-first;
    for(i=0;i<16;++i) after[i]=*getmemref(&apr->membus,i,1,NULL);
    if(old) {
        /* Input 5 is converted to 6, and the SF adjacent register
         * is overwritten by the extra MQ write. */
        assert((input&RT)==5);assert(fp_round(6,1,1,&result));
        assert(after[ac]==result && after[ac+1]!=before[ac+1]);
    } else {
        assert(after[ac]==result);
        for(i=0;i<16;++i) if(i!=ac)
            assert(after[i]==(pair && i==ac+1?0:before[i]));
    }
    assert(*getmemref(&apr->membus,DATA,1,NULL)==0);
    chanfree(apr->clkchan);chanfree(apr->rptchan);chanfree(rtcchan);
    free(((CMem *)core->module)->filename);free(((CMem *)core->module)->core);
    free(core->module);free(core);free(fast->module);free(fast);free(apr);
    return ticks;
}

int threadmain(int argc,char **argv)
{
    static const unsigned int regs[]={1,4,13};
    unsigned int width,pair,r,n,k,high,mask;
    uint64_t ticks;
    word input;
    (void)argc;(void)argv;debugfp=stderr;
    puts("width\tpair\tac\tinput_octal\tticks");
    for(r=0;r<sizeof regs/sizeof regs[0];++r)
        for(pair=0;pair<2;++pair) {
            (void)sequence(regs[r],9,pair,5,1);
            for(width=9;width<=18;width+=9) {
                mask=(1U<<width)-1;
                /* Every 9-bit value; 18-bit values on a deterministic
                 * stride plus all power-of-two boundaries. */
                for(n=0;n<=mask;n+=width==9?1:257)
                    for(high=0;high<2;++high) {
                        input=n|(high?(FW^mask):0);
                        ticks=sequence(regs[r],width,pair,input,0);
                        printf("%u\t%u\t%u\t%012llo\t%llu\n",width,pair,regs[r],(unsigned long long)input,(unsigned long long)ticks);
                    }
                for(k=0;k<=width;++k) for(high=0;high<2;++high) {
                    n=((1U<<k)-1)&mask;
                    input=n|(high?(FW^mask):0);
                    ticks=sequence(regs[r],width,pair,input,0);
                    printf("%u\t%u\t%u\t%012llo\t%llu\n",width,pair,regs[r],(unsigned long long)input,(unsigned long long)ticks);
                    if(k<width) {
                        input=(1U<<k)|(high?(FW^mask):0);
                        ticks=sequence(regs[r],width,pair,input,0);
                        printf("%u\t%u\t%u\t%012llo\t%llu\n",width,pair,regs[r],(unsigned long long)input,(unsigned long long)ticks);
                    }
                }
            }
        }
    return 0;
}
