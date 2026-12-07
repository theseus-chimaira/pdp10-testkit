/* Exact emitted stack forms, full saved executive return word, and
 * independent push/pop alias handling. No interrupt delivery. */
#include <stdint.h>
static void stack_flags(const char *, uint64_t);
#define PRICE_PULSE_HOOK stack_flags
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN
#undef PRICE_PULSE_HOOK

static unsigned int seed, flags_after, overflow;

static void stack_flags(const char *name, uint64_t ticks)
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
        if (flags!=flags_after || !!current->cpa_pdl_ov!=overflow) {
            fprintf(stderr,"stack flags got %u/%u expected %u/%u\n",
                    flags,!!current->cpa_pdl_ov,flags_after,overflow);
            exit(1);
        }
    }
}

int threadmain(int argc,char **argv)
{
    unsigned int key,op,x,y,ea,top,pc,j,n,addresses[4];
    unsigned long long sv,xv,dv;
    word sp,index,data,pushed,initial,final,before[4],after;
    int got,push,transfer;
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    while ((got=scanf("%u %o %u %o %o %o %llo %llo %llo %u",
                       &key,&op,&x,&y,&ea,&pc,&sv,&xv,&dv,&seed))==10) {
        sp=sv;index=xv;data=dv;pushed=(sp+01000001)&FW;
        top=pushed&RT;push=op==0260||op==0261;
        transfer=op==0260||op==0263;
        initial=push?sp:pushed;final=push?pushed:sp;
        assert(top!=017 && top<040000 && top!=ENTRY && top!=pc);
        assert(((y+(x?index:0))&RT)==ea);
        assert(!x || x!=017);
        flags_after=seed|(transfer?1:0);
        overflow=push?((sp>>18)==RT):((pushed>>18)==0);
        n=0;addresses[n]=017;before[n++]=initial;
        addresses[n]=top;before[n++]=push?0:data;
        if(op==0261||op==0262) {
            if(ea==top) before[1]=data;
            else {assert(ea!=017);addresses[n]=ea;before[n++]=op==0261?data:0;}
        }
        if(x) {
            for(j=0;j<n&&addresses[j]!=x;++j) {}
            if(j==n) {addresses[n]=x;before[n++]=index;}
            else before[j]=index;
            if(op==0261&&x==ea) data=index;
            if(!push&&x==top) data=index;
        }
        for(j=0;j<n;++j) {
            after=before[j];
            if(addresses[j]==top&&op==0260) after=((word)seed<<32)|(ENTRY+1);
            if(addresses[j]==top&&op==0261) after=data;
            if(addresses[j]==ea&&op==0262) after=data;
            if(addresses[j]==017) after=final;
            cell(addresses[j],before[j],after,FW);
        }
        for(j=0;j<16;++j) {
            unsigned int k;
            for(k=0;k<n && addresses[k]!=j;++k) {}
            if(k==n) cell(j,0123456701234ULL+j,0123456701234ULL+j,FW);
        }
        probe("stack-v215",op,017,x,0,y,pc,key);
    }
    return got!=EOF||ferror(stdin);
}
