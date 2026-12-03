/* Type 166 shift and control timing: all effective shift counts and
 * four fixed outer address configurations. Independent word and
 * next-PC oracles; timing measured from IT0 to IT0. */
#include <stdint.h>
static void observe_flags(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe_flags
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

/* Seed sticky flags before the first fetch, and check them at
 * the second fetch. Other probes leave the reset flags untouched. */
static unsigned int flag_check, flag_input, flag_expected;

static void observe_flags(const char *name, uint64_t ticks)
{
    unsigned int got;
    (void)ticks;
    if (!flag_check || strcmp(name,"it0")) return;
    if (!fetches) {
        current->ar_ov_flag = !!(flag_input&8);
        current->ar_cry0_flag = !!(flag_input&4);
        current->ar_cry1_flag = !!(flag_input&2);
        current->ar_pc_chg_flag = !!(flag_input&1);
    } else if (fetches==1) {
        got = (current->ar_ov_flag?8U:0U) |
              (current->ar_cry0_flag?4U:0U) |
              (current->ar_cry1_flag?2U:0U) |
              (current->ar_pc_chg_flag?1U:0U);
        if (got!=flag_expected) {
            fprintf(stderr,"flag check %u: input %o got %o expected %o\n",
                    flag_check,flag_input,got,flag_expected);
            exit(1);
        }
    }
}

/* Fixed memory/fast-register fixture. Index 1 is the only index
 * input here. Do not extrapolate the core overlap to arbitrary
 * index arithmetic or different memory configurations. */
static unsigned int ea_ticks(unsigned int ea,unsigned int af)
{
    if (af&2) return 4700;
    if (af&1) return 645+carry_extra((ea-1)&RT,1,0);
    return 0;
}

static unsigned int shift_ticks(unsigned int op,int n,unsigned int af)
{
    return (op>=0244?5550U:4650U)+75U*(n<0?-n:n)
           +ea_ticks((unsigned int)n&RT,af);
}

static void check_ticks(const char *kind,unsigned int ticks)
{
    if (second-first!=ticks) {
        fprintf(stderr,"%s timing: got %llu expected %u\n",kind,
                (unsigned long long)(second-first),ticks);
        exit(1);
    }
}

static void special_address(const char *kind, unsigned int op,
                            unsigned int ac, unsigned int ea,
                            unsigned int af, unsigned int key,
                            unsigned int pc)
{
    unsigned int y = ea, x = 0, ind = 0;
    if (af & 2) {
        cell(OUTPTR, ea, ea, FW);
        y = OUTPTR; ind = 1;
    }
    if (af & 1) {
        x = 5; y = (y-1)&RT;
        cell(x,1,1,FW);
    }
    probe(kind,op,ac,x,ind,y,pc,4*key+af);
}

static void all_shifts(void)
{
    static const unsigned int ops[] = {0240,0241,0242,0244,0245,0246};
    unsigned int i, k, af, ea;
    int n;
    word a,b,h,l;
    for (i=0;i<sizeof ops/sizeof ops[0];++i)
        for (n=-256;n<=255;++n)
            for (k=0;k<2;++k)
                for (af=0;af<4;++af) {
                    a=k?0623456701234ULL:0123456701234ULL;
                    b=k?0254321076543ULL:0654321076543ULL;
                    h=a; l=b;
                    shift_result(ops[i],n,&h,&l);
                    cell(1,a,h,FW); cell(2,b,l,FW);
                    ea=(unsigned int)n&RT;
                    special_address("shift-full",ops[i],1,ea,af,
                                    2*(unsigned int)(n+256)+k,ENTRY+1);
                    if (second-first != shift_ticks(ops[i],n,af)) {
                        fprintf(stderr,"shift formula %03o count %d form %u: %llu\n",
                                ops[i],n,af,(unsigned long long)(second-first));
                        exit(1);
                    }
                }
}

static void jumps(void)
{
    unsigned int af;
    for (af=0;af<4;++af) {
        cell(1,0123456701234ULL,0123456701234ULL,FW);
        special_address("jrst-plain",0254,0,TARGET,af,0,TARGET);
        check_ticks("JRST",4150+ea_ticks(TARGET,af));
        special_address("jfcl-zero",0255,0,TARGET,af,0,ENTRY+1);
        check_ticks("JFCL",3451+ea_ticks(TARGET,af));
    }
}

/* JFCL tests the intersection of its four-bit mask and the
 * four sticky flags; selected flags clear even on a fallthrough.
 * A taken branch sets the PC-change flag before mask clearing. */
static void flag_jumps(void)
{
    unsigned int mask,flags,af,taken;
    flag_check=1;
    for (mask=0;mask<16;++mask)
        for (flags=0;flags<16;++flags)
            for (af=0;af<4;++af) {
                taken=!!(mask&flags);
                flag_input=flags;
                flag_expected=(flags|(taken?1U:0U))&~mask;
                cell(1,0123456701234ULL,0123456701234ULL,FW);
                special_address("jfcl-mask",0255,mask,TARGET,af,
                                16*mask+flags,taken?TARGET:ENTRY+1);
                check_ticks("JFCL mask",(taken?4150U:3451U)+ea_ticks(TARGET,af));
            }
    flag_check=0;
}

/* FSC changes the exponent, not the signed fraction. The negative
 * representation complements the exponent. The 9-bit signed scale
 * sum determines range overflow; the stored exponent wraps. */
static void scales(void)
{
    static const int exps[]={1,128,254};
    unsigned int i,neg,af;
    int n,e,scaled;
    word a,r,frac;
    flag_check=2;
    flag_input=0;
    for (i=0;i<sizeof exps/sizeof exps[0];++i)
        for (neg=0;neg<2;++neg)
            for (n=-256;n<=255;++n)
                for (af=0;af<4;++af) {
                    e=exps[i]; scaled=e+n;
                    frac=neg?((word)1<<25):((word)3<<25);
                    a=(neg?F0:0)|((word)(neg?255-e:e)<<27)|frac;
                    r=(neg?F0:0)|
                      ((word)((neg?255-scaled:scaled)&255)<<27)|frac;
                    flag_expected=scaled<0||scaled>255?8U:0U;
                    cell(1,a,r,FW);
                    special_address("fsc-full",0132,1,(unsigned int)n&RT,
                                    af,((i*2+neg)*512)+(n+256),ENTRY+1);
                    check_ticks("FSC",4851+ea_ticks((unsigned int)n&RT,af));
                }
    flag_check=0;
}

/* All possible increment/decrement carry-chain lengths, with
 * signed boundaries and deterministic additional word patterns.
 * Compare the result word and signed branch predicate separately. */
static void counted_jumps(void)
{
    unsigned int family,c,k,af,op,ticks,taken;
    word a,r;
    int relation;
    for (family=0;family<3;++family)
        for (c=0;c<8;++c)
            for (k=0;k<76;++k)
                for (af=0;af<4;++af) {
                    if (k<37) a=((word)1<<k)-1;
                    else if (k<74) a=FW^(((word)1<<(k-37))-1);
                    else a=k==74?0123456701234ULL:0654321076543ULL;
                    r=family==0?a:family==1?(a+1)&FW:(a-1)&FW;
                    relation=r==0?0:r&F0?-1:1;
                    taken=condition(c,relation);
                    op=(family==0?0320:family==1?0340:0360)+c;
                    ticks=family==0?5150:family==1?
                          5215+carry_extra(a,1,0):
                          5415+carry_extra(a,1,1);
                    cell(1,a,r,FW);
                    special_address(family==0?"jump-full":
                                    family==1?"aoj-full":"soj-full",
                                    op,1,TARGET,af,k,
                                    taken?TARGET:ENTRY+1);
                    check_ticks("counted jump",ticks+ea_ticks(TARGET,af));
                }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    all_shifts();
    jumps();
    flag_jumps();
    scales();
    counted_jumps();
    return 0;
}
