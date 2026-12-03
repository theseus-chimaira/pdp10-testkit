/* Stack and BLT operand configurations, core code and Type 162 ACs.
 * Memory result oracle for BLT implements the actual forward copy,
 * including source/destination overlap. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static void stack_samples(void)
{
    static const unsigned int ends[]={010,01777,02000,03777,04000};
    static const unsigned int counts[]={0777740,0777770,0777000,0777400};
    unsigned int s,k,f,af,spaddr,addr,x,y,ind;
    word sp,pushed;
    for (s=0;s<sizeof ends/sizeof ends[0];++s)
        for (k=0;k<sizeof counts/sizeof counts[0];++k)
            for (f=0;f<2;++f)
                for (af=0;af<4;++af) {
                    spaddr=ends[s];addr=f?DATA:3;
                    sp=((word)counts[k]<<18)|spaddr;
                    pushed=(sp+01000001)&FW;
                    cell(017,sp,pushed,FW);
                    cell(addr,012345,012345,FW);
                    cell(spaddr+1,0,012345,FW);
                    addressed(f?"push-core":"push-ac",0261,017,addr,af,s*8+k);
                    cell(017,pushed,sp,FW);
                    cell(addr,0,012345,FW);
                    cell(spaddr+1,012345,012345,FW);
                    addressed(f?"pop-core":"pop-ac",0262,017,addr,af,s*8+k);
                }
    for (s=0;s<sizeof ends/sizeof ends[0];++s)
        for (k=0;k<sizeof counts/sizeof counts[0];++k)
            for (af=0;af<4;++af) {
                spaddr=ends[s];sp=((word)counts[k]<<18)|spaddr;
                pushed=(sp+01000001)&FW;
                x=af&1?5:0;ind=!!(af&2);y=ind?OUTPTR:TARGET;
                if (ind) cell(OUTPTR,TARGET,TARGET,FW);
                if (x) {cell(x,1,1,FW);--y;}
                cell(017,sp,pushed,FW);
                cell(spaddr+1,0,ENTRY+1,RT);
                probe("pushj-form",0260,017,x,ind,y,TARGET,
                      4*(s*8+k)+af);
                /* POPJ target comes from the stack. Its E is
                 * nevertheless calculated by the processor. */
                y=ind?OUTPTR:0;
                if (ind) cell(OUTPTR,0,0,FW);
                if (x) {cell(x,1,1,FW);y=(y-1)&RT;}
                cell(017,pushed,sp,FW);
                cell(spaddr+1,TARGET,TARGET,FW);
                probe("popj-form",0263,017,x,ind,y,TARGET,
                      4*(s*8+k)+af);
            }
}

static void blt_samples(void)
{
    static const unsigned int srcs[]={DATA,010,DATA,2,DATA,DATA+1,01770,03770};
    static const unsigned int dsts[]={DEST,DEST,010,010,DATA+1,DATA,03770,01770};
    unsigned int kind,n,af,i,src,dst,key;
    word before[128],after[128];
    /* Use separate source/dest windows, not a contiguous array
     * across disjoint core and fast memory. */
    unsigned int addresses[128],used,j,si,di;
    for (kind=0;kind<sizeof srcs/sizeof srcs[0];++kind) {
        src=srcs[kind];dst=dsts[kind];
        for (n=1;n<=(src<16||dst<16?4U:48U);n+=1)
            for (af=0;af<4;++af) {
                /* AC 1 contains the BLT pointer, AC 5 indexes E. */
                if ((af&1) && ((src<=5&&src+n>5)||(dst<=5&&dst+n>5))) continue;
                used=0;
                for (i=0;i<n;++i) {
                    unsigned int candidates[2]={src+i,dst+i};
                    for (j=0;j<2;++j) {
                        unsigned int a=candidates[j];
                        unsigned int t;
                        for (t=0;t<used&&addresses[t]!=a;++t) {}
                        if (t==used) {
                            addresses[used]=a;
                            before[used]=after[used]=0123456700000ULL+a;
                            ++used;
                        }
                    }
                }
                for (i=0;i<n;++i) {
                    for (si=0;addresses[si]!=src+i;++si) {}
                    for (di=0;addresses[di]!=dst+i;++di) {}
                    after[di]=after[si];
                }
                for (i=0;i<used;++i)
                    cell(addresses[i],before[i],after[i],FW);
                cell(1,((word)src<<18)|dst,0,0);
                key=kind*64+n;
                {
                    /* Pointer outside all tested transfer windows. */
                    unsigned int y=dst+n-1,x=0,ind=0;
                    if (af&2) {cell(05000,y,y,FW);y=05000;ind=1;}
                    if (af&1) {cell(5,1,1,FW);x=5;--y;}
                    probe("blt-transfer",0251,1,x,ind,y,ENTRY+1,4*key+af);
                }
            }
    }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    stack_samples();
    blt_samples();
    return 0;
}
