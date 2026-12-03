/* Validate the static divider against the previously measured fixed
 * path table and independent signed quotient/remainder oracles. */
#include "pdp6-divide-price-v1.h"
#define PRICE_MULDIV_NO_MAIN
#include "test-aap-price-muldiv-v1.c"
#undef PRICE_MULDIV_NO_MAIN

static uint64_t fixed[8][3][4];
static unsigned int old_cases,wide_cases;

static void read_fixed(const char *path)
{
    FILE *f=fopen(path,"r");
    char line[256],operand[32],rule[32];
    unsigned int op,form,k,n=0;
    unsigned long long value;
    assert(f && fgets(line,sizeof line,f));
    while (fgets(line,sizeof line,f)) {
        if (sscanf(line,"%o %31s %u %llu %31s",&op,operand,
                   &form,&value,rule)!=5) abort();
        if (strcmp(rule,"divide-pulse")) continue;
        k=!strcmp(operand,"ac")?0:!strcmp(operand,"core")?1:
          !strcmp(operand,"immediate")?2:3;
        assert(op>=0230&&op<=0237&&k<3&&form<4&&value);
        assert(!fixed[op-0230][k][form]);
        fixed[op-0230][k][form]=value;
        ++n;
    }
    fclose(f);
    assert(n==56);
}

static void check(unsigned int group,unsigned int mode,unsigned int f,
                  unsigned int af,unsigned int key,word h,word l,
                  int64_t b,int64_t q,int64_t r,int wide)
{
    struct pdp6_div_price prediction;
    unsigned int ea=mode==1?(unsigned int)b:f?DATA:3;
    unsigned int op=0230+group*4+mode;
    unsigned int address=af&2?OUTPTR:ea;
    unsigned int ea_ticks=af&1?165+carry_extra((address-1)&RT,1,0):0;
    uint64_t base=fixed[op-0230][mode==1?2:f][af];
    uint64_t expected;
    assert(base);
    if (!pdp6_div_predict(h,l,encoded(b),group,&prediction) ||
        prediction.quotient!=encoded(q) || prediction.remainder!=encoded(r)) {
        fprintf(stderr,"static result mismatch op %03o key %u h=%012llo l=%012llo b=%lld q=%lld r=%lld\n",
                op,key,(unsigned long long)h,(unsigned long long)l,
                (long long)b,(long long)q,(long long)r);
        exit(1);
    }
    expected=base+prediction.ar_ticks+prediction.sign_ticks+ea_ticks;
    cell(1,h,mode==2?h:encoded(q),FW);
    cell(2,l,mode==2?l:encoded(r),FW);
    if (mode!=1) {
        cell(ea,encoded(b),mode>=2?encoded(q):encoded(b),FW);
        cell(ea+1,0654321,0654321,FW);
    }
    addressed(wide?(mode==1?"wide-divide-immediate":f?"wide-divide-core":"wide-divide-ac"):
                   (mode==1?"divide-immediate":f?"divide-core":"divide-ac"),
              op,1,ea,af,key);
    if (second-first!=expected || divide_steps!=36 ||
        ar_ticks!=prediction.ar_ticks+ea_ticks || ar_active) {
        fprintf(stderr,"static price mismatch op %03o key %u expected %llu got %llu\n",
                op,key,(unsigned long long)expected,(unsigned long long)(second-first));
        exit(1);
    }
    if (wide) ++wide_cases;else ++old_cases;
}

static void previous(void)
{
    static const int64_t vals[]={0,1,-1,3,-3,17,-17,
                              0777777,-0777777,010000000,-010000000};
    unsigned int group,mode,f,i,j,af;
    int64_t q,r,b,n;
    word h,l;
    for (group=0;group<2;++group)
        for (mode=0;mode<4;++mode)
            for (f=0;f<(mode==1?1U:2U);++f)
                for (i=0;i<sizeof vals/sizeof vals[0];++i)
                    for (j=1;j<sizeof vals/sizeof vals[0];++j) {
                        q=vals[i];b=vals[j];
                        if (mode==1&&(b<0||b>RT)) continue;
                        r=(q==0||b==1||b==-1)?0:((q<0)==(b<0)?1:-1);
                        n=q*b+r;
                        if (!group&&(n<-(int64_t)F0||n>=(int64_t)F0)) continue;
                        if (group) signed_pair(n,&h,&l);
                        else {h=encoded(n);l=012345;}
                        for (af=0;af<4;++af)
                            check(group,mode,f,af,i*16+j,h,l,b,q,r,0);
                    }
    assert(old_cases==5232);
}

static int64_t as_signed(word a)
{
    return a&F0?(int64_t)a-(int64_t)(F0<<1):(int64_t)a;
}

static void wide(void)
{
    unsigned int group,mode,f,i,af;
    int64_t a,b,q,r,n;
    word h,l;
    random_state=UINT64_C(0xd10a166c);
    for (group=0;group<2;++group)
        for (mode=0;mode<4;++mode)
            for (f=0;f<(mode==1?1U:2U);++f)
                for (i=0;i<96;++i) {
                    b=as_signed(next_word());
                    if (mode==1) b=(int64_t)((word)b&RT);
                    if (i%8==0) b=1;
                    if (i%8==1&&mode!=1) b=-1;
                    if (i%8==2) b=3;
                    if (i%8==3&&mode!=1) b=-(int64_t)MAG;
                    if (!b) b=1;
                    if (group) {
                        /* Independently construct a full-width dividend
                         * from a quotient and remainder. The low digit
                         * addition can carry or borrow into the high. */
                        q=as_signed(next_word());
                        if (q==-(int64_t)F0) q=-(int64_t)MAG;
                        if (i%8==4) q=(int64_t)MAG;
                        if (i%8==5) q=-(int64_t)MAG;
                        r=(int64_t)(next_word()%(uint64_t)(b<0?-b:b));
                        if ((q<0)!=(b<0)) r=-r;
                        product_pair(q,b,&h,&l);
                        n=(int64_t)(l&MAG)+r;
                        if (n<0) h=(h-1)&FW;
                        else if (n>=(int64_t)F0) h=(h+1)&FW;
                        l=((word)n&MAG)|(h&F0);
                    } else {
                        a=as_signed(next_word());
                        if (a==-(int64_t)F0) a=-(int64_t)MAG;
                        if (i%8==4) a=(int64_t)MAG;
                        if (i%8==5) a=-(int64_t)MAG;
                        h=encoded(a);l=012345;
                        q=a/b;r=a%b;
                    }
                    for (af=0;af<4;++af)
                        check(group,mode,f,af,i,h,l,b,q,r,1);
                }
}

int threadmain(int argc,char **argv)
{
    assert(argc==2);
    debugfp=stderr;
    read_fixed(argv[1]);
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    previous();
    wide();
    assert(wide_cases==5376);
    fprintf(stderr,"Static division price: %u previous + %u wide cases PASS\n",
            old_cases,wide_cases);
    return 0;
}
