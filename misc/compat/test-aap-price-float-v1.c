/* PDP-6 signed, exactly representable floating operand samples.
 * No host floating arithmetic or rounding assumptions. */
#define PRICE_OPERANDS_NO_MAIN
#include "test-aap-price-operands-v1.c"
#undef PRICE_OPERANDS_NO_MAIN

/* Encode an exactly representable rational in the 36-bit format.
 * Test inputs are small enough that scaling is safe in uint64_t.
 * Return false for nonrepresentable fractions, not an approximation. */
static int fp_exact(int64_t n,uint64_t d,word *result)
{
    uint64_t m;
    int e=128;
    assert(d);
    if (!n) {*result=0;return 1;}
    m=n<0?(uint64_t)(-n):(uint64_t)n;
    while (m>=d) {d*=2;++e;}
    while (2*m<d) {m*=2;--e;}
    if (e<0||e>255) return 0;
    m<<=27;
    if (m%d) return 0;
    *result=((word)e<<27)|(m/d);
    if (n<0) *result=(-*result)&FW;
    return 1;
}

static void signed_float(void)
{
    static const int64_t vals[]={0,1,-1,2,-2,3,-3,8,-8,32,-32,128,-128};
    unsigned int group,mode,f,i,j,af,ea;
    int64_t a,b,num;
    uint64_t den;
    word aw,bw,r;
    for (group=0;group<4;++group)
        for (mode=0;mode<8;++mode) {
            /* Long-result and rounded-immediate encodings are
             * outside this single-word operand fixture. */
            if ((mode&3)==1) continue;
            for (f=0;f<2;++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=0;j<sizeof vals/sizeof vals[0];++j) {
                        a=vals[i];b=vals[j];
                        if (group==3 && !b) continue;
                        if (group==0) {num=a+b;den=2;}
                        else if (group==1) {num=a-b;den=2;}
                        else if (group==2) {num=a*b;den=4;}
                        else {num=b<0?-a:a;den=b<0?-b:b;}
                        if (!fp_exact(num,den,&r)) continue;
                        assert(fp_exact(a,2,&aw)&&fp_exact(b,2,&bw));
                        ea=f?DATA:3;
                        for (af=0;af<4;++af) {
                            cell(1,aw,(mode&3)==2?aw:r,FW);
                            cell(ea,bw,(mode&3)>=2?r:bw,FW);
                            addressed(f?"float-exact-core":"float-exact-ac",
                                      0140+group*8+mode,1,ea,af,i*16+j);
                        }
                    }
        }
}

int threadmain(int argc,char **argv)
{
    (void)argc;(void)argv;
    debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    signed_float();
    return 0;
}
