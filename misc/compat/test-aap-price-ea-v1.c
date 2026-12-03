/* Independent Type 166 effective-address and complete instruction probe.
 * Core code, one private Type 161C bank, Type 162 fast ACs.
 * Verify full-width index arithmetic and finite indirect chains. */
#include <stdint.h>
static void observe_ea(const char *, uint64_t);
#define PRICE_PULSE_HOOK observe_ea
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static unsigned int resolved, expected_ea, ea_seen;
static uint64_t ea_clock;

static void observe_ea(const char *name,uint64_t ticks)
{
    if (strcmp(name,"ft0")) return;
    resolved=(unsigned int)(current->c.mb&RT);
    ea_clock=ticks;
    ++ea_seen;
}

static void sample(const char *kind,unsigned int op,unsigned int x,
                   unsigned int ind,unsigned int y,unsigned int ea,
                   unsigned int key)
{
    const word value=0654321076543ULL;
    expected_ea=ea;
    ea_seen=0;
    if (op==0201) cell(1,0,ea,FW);
    else if (op==0200) {cell(1,0,value,FW);cell(ea,value,value,FW);}
    else if (op==0202) {cell(1,value,value,FW);cell(ea,0,value,FW);}
    else cell(1,0,0,FW);
    probe(kind,op,op==0254?0:1,x,ind,y,op==0254?ea:ENTRY+1,key);
    if (ea_seen!=1 || resolved!=expected_ea || ea_clock<first) {
        fprintf(stderr,"%s %03o key %u: EA %06o expected %06o (%u fetch stages)\n",
                kind,op,key,resolved,expected_ea,ea_seen);
        exit(1);
    }
    /* A second record is an internal stage, NOT a second interval. */
    printf("%s-stage\t%03o\t%u\t0\t%llu\n",kind,op,key,
           (unsigned long long)(ea_clock-first));
}

static uint64_t state=166;

static word random_word(void)
{
    state^=state<<13;state^=state>>7;state^=state<<17;
    return state&FW;
}

/* Direct MOVEI permits any 18-bit result without touching uninstalled
 * memory. Construct every carry-chain length,
 * including carries that continue into the discarded left half. */
static void direct_samples(void)
{
    unsigned int n,y,x;
    word index;
    for (n=0;n<=36+128;++n) {
        if (n<=36) {
            y=n>=18?RT:((1U<<n)-1);
            index=1;
            if (n>18) index|=(((word)1<<n)-1)&LT;
        } else {
            y=(unsigned int)(random_word()&RT);
            index=random_word();
        }
        /* Rotate through every real index AC except AC1, which is
         * the result register in this fixture. */
        x=2+n%14;
        cell(x,index,index,FW);
        sample("ea-direct",0201,x,0,y,(y+index)&RT,n);
    }
    /* X=0 never indexes, even when AC0 is nonzero. */
    for (n=0;n<18;++n) {
        y=(1U<<n)-1;
        cell(0,FW,FW,FW);
        sample("ea-direct",0201,0,0,y,y,165+n);
    }
}

/* Each stage may refer to a core pointer or fast AC pointer. Index
 * registers are distinct from pointer cells, result and final operand.
 * Nonzero ignored high bits of indirect words are deliberately set. */
static void chain_samples(void)
{
    static const unsigned int ops[]={0201,0200,0202,0254};
    static const word indices[]={0,1,FW,0400000000000ULL,
        0777777000001ULL,0123456543210ULL,0000000400000ULL,
        0777777777776ULL,0000000777777ULL,0525252525252ULL};
    unsigned int depth,mask,mode,k,o,loc,j,target,ea,x,y,ind,key;
    unsigned int ptr[6],reg[7],field[7];
    word value;
    for (depth=0;depth<=6;++depth)
        for (mask=0;mask<(1U<<depth);++mask)
            for (mode=0;mode<3;++mode)
                for (k=0;k<sizeof indices/sizeof indices[0];++k)
                    for (o=0;o<sizeof ops/sizeof ops[0];++o)
                        for (loc=0;loc<(o==3?1U:2U);++loc) {
                            /* No branch into fast ACs: the branch target
                             * cell is overwritten by the probe's sentinel. */
                            ea=o==3?TARGET:loc?DATA:3;
                            for (j=0;j<depth;++j)
                                ptr[j]=(mask&(1U<<j))?02000+010*j:010+j;
                            for (j=0;j<=depth;++j) {
                                target=j<depth?ptr[j]:ea;
                                x=(mode==0 || (mode==2 && !(j&1)))?0:5+j%3;
                                value=indices[(k+j%3)%10];
                                /* The three index registers are reused,
                                 * with exactly the same value at each use. */
                                reg[j]=x;
                                field[j]=(target-(x?value&RT:0))&RT;
                            }
                            for (j=0;j<3;++j) {
                                value=indices[(k+j)%10];
                                cell(5+j,value,value,FW);
                            }
                            for (j=0;j<depth;++j) {
                                ind=j+1<depth;
                                value=ins(0525,012,reg[j+1],ind,field[j+1]);
                                cell(ptr[j],value,value,FW);
                            }
                            key=((((depth*64+mask)*3+mode)*10+k)*4+o)*2+loc;
                            sample("ea-chain",ops[o],reg[0],depth!=0,field[0],ea,key);
                        }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    direct_samples();
    chain_samples();
    return 0;
}
