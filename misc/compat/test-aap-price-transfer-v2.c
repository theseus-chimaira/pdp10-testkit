/* Independent extension of the Type 166 transfer timing fixture.
 * Vary stack carries, transfer length, overlap, and fast/core boundary
 * crossings.  The host timing model is not used to compute results. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static void stack_samples(void)
{
    static const unsigned int ends[] = {
        010,011,013,014,015,017,020,037,077,0177,0377,
        01777,03777,07777,017777
    };
    static const unsigned int counts[] = {
        0777776,0777775,0777773,0777767,0777757,0777377,0773777,0400000
    };
    unsigned int s,k,af,f,addr,top,x,y,ind,key;
    word sp,pushed;
    for (s=0;s<sizeof ends/sizeof ends[0];++s)
        for (k=0;k<sizeof counts/sizeof counts[0];++k)
            for (af=0;af<4;++af) {
                sp=((word)counts[k]<<18)|ends[s];
                pushed=(sp+01000001)&FW;
                top=ends[s]+1;
                key=s*8+k;
                for (f=0;f<2;++f) {
                    addr=f?DATA:3;
                    cell(017,sp,pushed,FW);
                    cell(addr,012345,012345,FW);
                    cell(top,0,012345,FW);
                    addressed(f?"push-core":"push-ac",0261,017,addr,af,key);
                    cell(017,pushed,sp,FW);
                    cell(addr,0,012345,FW);
                    cell(top,012345,012345,FW);
                    addressed(f?"pop-core":"pop-ac",0262,017,addr,af,key);
                }
                x=af&1?5:0;ind=!!(af&2);y=ind?OUTPTR:TARGET;
                if (ind) cell(OUTPTR,TARGET,TARGET,FW);
                if (x) {cell(x,1,1,FW);--y;}
                cell(017,sp,pushed,FW);
                cell(top,0,ENTRY+1,RT);
                probe("pushj-form",0260,017,x,ind,y,TARGET,4*key+af);
                y=ind?OUTPTR:0;
                if (ind) cell(OUTPTR,0,0,FW);
                if (x) {cell(x,1,1,FW);y=(y-1)&RT;}
                cell(017,pushed,sp,FW);
                cell(top,TARGET,TARGET,FW);
                probe("popj-form",0263,017,x,ind,y,TARGET,4*key+af);
            }
}

static void blt_samples(void)
{
    static const unsigned int pairs[][2] = {
        {010,01200},{01200,2},{2,010},{013,03000},{03000,013},
        {013,014},{01200,01200},{01200,01201},{01201,01200},
        {01600,01777},{02000,01777},{01770,03770},{03770,01770},
        {07677,010777},{017770,027770}
    };
    static const unsigned int lengths[] = {
        1,2,3,4,5,7,8,9,15,16,17,31,32,33,63,64,65,96,100
    };
    unsigned int addresses[200],kind,k,n,af,i,j,t,src,dst,used,si,di;
    unsigned int y,x,ind,key;
    word before[200],after[200];
    for (kind=0;kind<sizeof pairs/sizeof pairs[0];++kind)
        for (k=0;k<sizeof lengths/sizeof lengths[0];++k)
            for (af=0;af<4;++af) {
                src=pairs[kind][0];dst=pairs[kind][1];n=lengths[k];
                if ((af&1)&&((src<=5&&src+n>5)||(dst<=5&&dst+n>5))) continue;
                used=0;
                for (i=0;i<n;++i) {
                    unsigned int candidates[2]={src+i,dst+i};
                    for (j=0;j<2;++j) {
                        unsigned int a=candidates[j];
                        for (t=0;t<used&&addresses[t]!=a;++t) {}
                        if (t==used) {
                            addresses[used]=a;
                            before[used]=after[used]=(0123456700000ULL+a)&FW;
                            ++used;
                        }
                    }
                }
                /* The oracle copies in hardware order, not memmove order. */
                for (i=0;i<n;++i) {
                    for (si=0;addresses[si]!=src+i;++si) {}
                    for (di=0;addresses[di]!=dst+i;++di) {}
                    after[di]=after[si];
                }
                for (i=0;i<used;++i) cell(addresses[i],before[i],after[i],FW);
                cell(1,((word)src<<18)|dst,0,0);
                y=dst+n-1;x=0;ind=0;
                if (af&2) {cell(05000,y,y,FW);y=05000;ind=1;}
                if (af&1) {cell(5,1,1,FW);x=5;--y;}
                key=4*(kind*128+n)+af;
                probe("blt-transfer",0251,1,x,ind,y,ENTRY+1,key);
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
