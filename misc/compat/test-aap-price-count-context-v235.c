/* Static shift/rotate and FSC templates: independent result, PC,
 * flags and full AC state.
 * Effective count uses the sign bit and low eight bits, not an
 * operand fetch. A single disjoint indirect pointer is supported. */
#include <stdint.h>
static void observe_flags(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe_flags
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int seed, expected_flags;
static void observe_flags(const char *name, uint64_t ticks)
{
    unsigned int flags;
    (void)ticks;
    if (strcmp(name,"it0")) return;
    if (!fetches) {
        current->ar_ov_flag=!!(seed&8);
        current->ar_cry0_flag=!!(seed&4);
        current->ar_cry1_flag=!!(seed&2);
        current->ar_pc_chg_flag=!!(seed&1);
    } else if (fetches==1) {
        flags=(current->ar_ov_flag?8:0)|(current->ar_cry0_flag?4:0)|
              (current->ar_cry1_flag?2:0)|(current->ar_pc_chg_flag?1:0);
        assert(flags==expected_flags);
    }
}

int threadmain(int argc, char **argv)
{
    unsigned int key,op,ac,x,ind,y,ea,ptr,low,i;
    unsigned long long av,bv,xv;
    word a,b,h,l,before,after,oh,ol;
    int got,n,e,scaled,k,pair;
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while((got=scanf("%u %o %u %u %u %o %o %o %llo %llo %llo %u",
                     &key,&op,&ac,&x,&ind,&y,&ea,&ptr,&av,&bv,&xv,&seed))==12) {
        a=av;b=bv;h=a;l=b;low=(ac+1)&15;
        pair=op>=0244;
        assert(ac<16&&x<16&&ind<=1&&seed<16);
        assert(a<=FW&&b<=FW&&xv<=FW);
        assert(((y+(x?xv:0))&RT)==(ind?ptr:ea));
        assert(!x||x!=ac||xv==a);
        assert(!pair||!x||x!=low||xv==b);
        assert(!ind||(ptr<040000&&ptr!=ac&&ptr!=x&&
                      (!pair||ptr!=low)&&ptr!=ENTRY&&ptr!=ENTRY+1));
        n=(int)(ea&0377)-((ea&0400000)?256:0);
        expected_flags=seed;
        if(op!=0132) {
            assert(op==0240||op==0241||op==0242||op==0244||op==0245||op==0246);
            shift_result(op,n,&h,&l);
            if((op==0240||op==0244)&&n>0) {
                /* A discarded magnitude bit that differs from the sign
                 * sets sticky overflow. The low sign is replicated. */
                oh=a;ol=b;
                for(k=0;k<n;++k) {
                    if(!!(oh&F0)!=!!(oh&(F0>>1)))expected_flags|=8;
                    shift_result(op,1,&oh,&ol);
                }
                assert(oh==h&&ol==l);
            }
        }
        else {
            assert(op==0132);
            e=(int)((a>>27)&255);if(a&F0)e=255-e;
            scaled=e+n;
            h=(a&(F0|((1ULL<<27)-1)))|
              ((word)((a&F0?255-scaled:scaled)&255)<<27);
            if(scaled<0||scaled>255)expected_flags|=8;
        }
        for(i=0;i<16;++i) {
            before=(012345670123ULL+i*010203)&FW;
            if(i==ac)before=a;
            else if(pair&&i==low)before=b;
            else if(x&&i==x)before=xv;
            else if(ind&&i==ptr)before=ea;
            after=i==ac?h:pair&&i==low?l:before;
            cell(i,before,after,FW);
        }
        if(ind&&ptr>=16)cell(ptr,ea,ea,FW);
        probe("count-context-v235",op,ac,x,ind,y,ENTRY+1,key);
    }
    return got!=EOF||ferror(stdin);
}
