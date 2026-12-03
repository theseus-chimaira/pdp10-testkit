/* Ordinary integer word timing, with independent result oracles.
 * Cover all encodings in the supported families, including AC0
 * optional stores, all carry lengths, full-width index words,
 * and mixed fast/core indirect chains. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

static int representative(unsigned int k)
{
    return k==0||k==1||k==35||k==36||k==37||k==73||k==110||
           k==147||k==151||k==159;
}

static void operands(unsigned int k,word *a,word *b)
{
    if (k<37) {*a=((word)1<<k)-1;*b=1;}
    else if (k<74) {*a=FW^(((word)1<<(k-37))-1);*b=1;}
    else if (k<111) {*a=0;*b=k<110?(word)1<<(k-74):0;}
    else if (k<148) {*a=0;*b=FW^(((word)1<<(k-111))-1);}
    else {*a=(k*012345676543ULL)&FW;*b=((k^0525)*076543212345ULL)&FW;}
}

static int relation(word w)
{
    return !w?0:w&F0?-1:1;
}

static int compare(word a,word b)
{
    if ((a^b)&F0) return a&F0?-1:1;
    return a<b?-1:a>b?1:0;
}

/* Path construction: two disjoint index registers, two disjoint
 * indirect cells. The effective address is independently known. */
static void path_probe(unsigned int op,unsigned int ac,unsigned int addr,
                       unsigned int path,unsigned int k,unsigned int pc,
                       unsigned int key)
{
    static const word indices[]={0,1,FW,F0,0777777000001ULL,
        0123456543210ULL,0525252525252ULL,0000000777777ULL};
    word x=indices[k%8],z=FW^x,p;
    unsigned int y=addr,reg=0,ind=0;
    if (path) {cell(5,x,x,FW);cell(6,z,z,FW);}
    switch (path) {
    case 0: break;
    case 1: reg=5;y=(addr-x)&RT;break;
    case 2:
        p=ins(0525,012,6,0,(addr-z)&RT);cell(010,p,p,FW);
        y=010;ind=1;break;
    case 3:
        p=ins(0525,012,0,0,addr);cell(02000,p,p,FW);
        y=(02000-x)&RT;reg=5;ind=1;break;
    case 4:
        p=ins(0525,012,5,0,(addr-x)&RT);cell(010,p,p,FW);
        p=ins(0525,012,6,1,(010-z)&RT);cell(02000,p,p,FW);
        y=02000;ind=1;break;
    case 5:
        p=ins(0525,012,6,0,(addr-z)&RT);cell(02000,p,p,FW);
        p=ins(0525,012,0,1,02000);cell(010,p,p,FW);
        y=(010-x)&RT;reg=5;ind=1;break;
    }
    probe("word-general",op,ac,reg,ind,y,pc,key);
}

static void samples(void)
{
    unsigned int op,k,loc,ac,path,addr,mode,imm,opt,dep,key,skip,c;
    word a,b,v,r,ar,br,mask;
    for (op=0200;op<0700;++op) {
        if (!(op<=0217||op==0250||(op>=0270&&op<=0317)||
              (op>=0330&&op<=0377&&(op&010))||op>=0400)) continue;
        mode=op&3;
        imm=((op<=0217||(op>=0270&&op<=0277)||
              (op>=0400&&op<=0577))&&mode==1)||
            (op>=0300&&op<=0307)||(op>=0600&&!(op&010));
        opt=((op<=0217||(op>=0500&&op<=0577))&&mode==3)||
             (op>=0330&&op<=0377);
        dep=(op>=0210&&op<=0217)||(op>=0270&&op<=0317)||
             (op>=0350&&op<=0377);
        for (k=0;k<160;++k) {
            if (!dep&&!representative(k)) continue;
            operands(k,&a,&b);
            if (op>=0350&&op<=0377&&k<74) b=a;
            if (op>=0210&&op<=0217) {
                if (mode==2) a=b;
                if (k<37) a=b=((word)1<<k)&FW;
                else if (k<74) a=b=(-( (word)1<<(k-37)))&FW;
            }
            for (loc=0;loc<(imm?1U:2U);++loc)
                for (ac=opt?0:1;ac<=1;++ac)
                    for (path=0;path<6;++path) {
                        if (!representative(k)&&path!=k%6) continue;
                        addr=imm?b&RT:loc?DATA:3;
                        v=imm?addr:b;ar=a;br=b;skip=0;
                        if (op<=0217) {
                            r=mode==2?a:v;
                            if (op&010) {
                                if (!(op&4)||(r&F0)) r=(-r)&FW;
                            } else if (op&4) r=((r&RT)<<18)|(r>>18);
                            if (mode!=2&&(mode!=3||ac)) ar=r;
                            if (mode>=2) br=r;
                        } else if (op==0250) {ar=b;br=a;}
                        else if (op<=0277) {
                            r=((op&4)?a-v:a+v)&FW;
                            if (mode!=2) ar=r;
                            if (mode>=2) br=r;
                        } else if (op<=0317) skip=condition(op&7,compare(a,v));
                        else if (op<=0377) {
                            r=op>=0370?(b-1)&FW:op>=0350?(b+1)&FW:b;
                            br=r;if(ac) ar=r;
                            skip=condition(op&7,relation(r));
                        } else if (op<=0577) {
                            r=op<0500?logic((op>>2)&017,a,v):
                              halfword((op>>2)&017,mode==2?a:v,mode>=2?b:a);
                            r&=FW;
                            if (mode!=2&&(mode!=3||ac)) ar=r;
                            if (mode>=2) br=r;
                        } else {
                            mask=op&1?((v&RT)<<18)|(v>>18):v;
                            c=(op>>1)&3;
                            skip=c==1?!(a&mask):c==2?1:c==3?!!(a&mask):0;
                            c=(op>>4)&3;
                            ar=(c==0?a:c==1?a&~mask:c==2?a^mask:a|mask)&FW;
                        }
                        cell(ac,a,ar,FW);
                        if (!imm) cell(addr,b,br,FW);
                        key=(((k*2+loc)*2+ac)*6+path);
                        path_probe(op,ac,addr,path,k,ENTRY+1+skip,key);
                    }
        }
    }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    samples();
    return 0;
}
