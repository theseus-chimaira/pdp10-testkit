/* Inexact ordinary floating arithmetic: integer-only oracle.
 * Avoid exact half-ULP ties here; the architectural tie rule is a
 * separate semantic question, not assumed from host rounding. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

/* Normalize rational n/d and round to nearest, excluding ties.
 * Use binary fraction extraction to avoid overflowing a host word. */
static int fp_round(int64_t n,uint64_t d,int rounded,word *result)
{
    uint64_t m,q,r;
    int e=128;
    unsigned int bit;
    assert(d);
    if (!n) {*result=0;return 1;}
    m=n<0?(uint64_t)(-n):(uint64_t)n;
    while (m>=d) {d*=2;++e;}
    while (2*m<d) {m*=2;--e;}
    if (e<0||e>255) return 0;
    /* Generate 27 fraction bits by long division, so a large
     * exact product need not be shifted left by 27 in a host word. */
    q=0;r=m;
    for (bit=0;bit<27;++bit) {
        r*=2;q<<=1;
        if (r>=d) {r-=d;q|=1;}
    }
    if (rounded) {
        if (2*r==d) return 0;
        if (2*r>d) ++q;
    } else if (n<0&&r) ++q;
    if (q==(UINT64_C(1)<<27)) {q>>=1;++e;}
    if (e>255) return 0;
    *result=((word)e<<27)|q;
    if (n<0) *result=(-*result)&FW;
    return 1;
}

static void rounded_samples(unsigned int first_group,unsigned int last_group)
{
    /* Input values are numerator / 2^20. Chosen to exercise
     * normalization, exponent alignment, and inexact products.
     * Each input is itself exactly representable. */
    static const int64_t vals[]={1,3,7,17,1048576,1048577,1048579,
        1572865,2097151,4194303,67108863,134217727};
    const uint64_t scale=UINT64_C(1)<<20;
    unsigned int group,mode,f,i,j,sign,af,ea,key;
    int64_t a,b,num;
    uint64_t den;
    word aw,bw,r;
    for (group=first_group;group<last_group;++group)
        for (mode=4;mode<8;++mode) {
            if (mode==5) continue;
            for (f=0;f<2;++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=0;j<sizeof vals/sizeof vals[0];++j)
                        for (sign=0;sign<4;++sign) {
                            a=sign&1?-vals[i]:vals[i];
                            b=sign&2?-vals[j]:vals[j];
                            if (group==0) {num=a+b;den=scale;}
                            else if (group==1) {num=a-b;den=scale;}
                            else if (group==2) {num=a*b;den=scale*scale;}
                            else {num=b<0?-a:a;den=b<0?-b:b;}
                            /* Use normalized operands, and limit
                             * alignment to a meaningful 27-bit range. */
                            if (!fp_round(num,den,1,&r)) continue;
                            assert(fp_round(a,scale,1,&aw)&&fp_round(b,scale,1,&bw));
                            ea=f?DATA:3;key=(i*16+j)*4+sign;
                            for (af=0;af<4;++af) {
                                cell(1,aw,(mode&3)==2?aw:r,FW);
                                cell(ea,bw,(mode&3)>=2?r:bw,FW);
                                addressed(f?"round-core":"round-ac",
                                          0140+group*8+mode,1,ea,af,key);
                            }
                        }
        }
}

#ifndef PRICE_ROUND_NO_MAIN
int threadmain(int argc,char **argv)
{
    unsigned int first_group=0,last_group=4;
    if (argc==2 && !strcmp(argv[1],"addsub")) last_group=2;
    else if (argc==2 && !strcmp(argv[1],"multiply")) {first_group=2;last_group=3;}
    else if (argc==2 && !strcmp(argv[1],"divide")) first_group=3;
    else if (argc!=1) return 2;
    debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    rounded_samples(first_group,last_group);
    return 0;
}
#endif
