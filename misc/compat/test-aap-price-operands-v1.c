/* Extended PDP-6 operand samples. Reuse the direct probe harness,
 * preserving its exact IT0 boundary and independent memory checks.
 * These rows are samples, not proven bounds for arbitrary operands. */
#define threadmain price_control_threadmain
#include "test-aap-price-control-v1.c"
#undef threadmain

#define OUTPTR 01260
#define INPTR 01320
#define BYTECORE 01500
#define MAG (F0-1)

/* One level of outer indirection, with optional outer indexing.
 * An indexed-indirect instruction indexes the address of the
 * indirect word, not the final effective address. */
static void addressed(const char *kind, unsigned int op, unsigned int ac,
                      unsigned int ea, unsigned int form, unsigned int key)
{
    unsigned int y = ea, x = 0, ind = 0;
    if (form & 2) {
        cell(OUTPTR,ea,ea,FW);
        y = OUTPTR; ind = 1;
    }
    if (form & 1) {
        x = 5; y = (y-1)&RT;
        cell(x,1,1,FW);
    }
    probe(kind,op,ac,x,ind,y,ENTRY+1,4*key+form);
}

/* Sweep the carry-chain length. Include signed boundary patterns
 * separately. No overflowing host signed arithmetic is used. */
static uint64_t random_state = 166;
static word next_word(void)
{
    random_state ^= random_state << 13;
    random_state ^= random_state >> 7;
    random_state ^= random_state << 17;
    return random_state & FW;
}

static unsigned int carry_extra(word a, word b, unsigned int sub)
{
    unsigned int i, run=0, longest=0;
    if (sub) a = (~a)&FW;
    for (i=0;i<36;++i) {
        unsigned int x=(a>>i)&1, y=(b>>i)&1;
        if (x&&y) run=1;
        else if (x!=y && run) ++run;
        else run=0;
        if (run>longest) longest=run;
    }
    return longest ? 20*longest-15 : 0;
}

static void carry_samples(void)
{
    unsigned int sub, mode, f, k, af, ea;
    word a,b,r;
    uint64_t baseline[4];
    unsigned int extra;
    for (sub=0; sub<2; ++sub)
        for (mode=0; mode<4; ++mode)
            for (f=0; f<(mode==1 ? 1U : 2U); ++f)
                for (k=0; k<=37+32; ++k) {
                    if (k<=37) {
                        a = k==36 ? F0 : k==37 ? FW : ((word)1<<k)-1;
                        if (sub) a = (~a)&FW;
                        b = 1;
                    } else {
                        /* Reproducible random patterns, independent of
                         * the instruction addressing variant. */
                        a = next_word();
                        b = next_word();
                    }
                    if (mode==1) b &= RT;
                    for (af=0; af<4; ++af) {
                        r = (sub ? a-b : a+b)&FW;
                        ea = mode==1 ? (unsigned int)b : f ? DATA : 3;
                        cell(1,a,mode==2 ? a : r,FW);
                        if (mode!=1) cell(ea,b,mode>=2 ? r : b,FW);
                        addressed(mode==1 ? "carry-immediate" :
                                  f ? "carry-core" : "carry-ac",
                                  0270+sub*4+mode,1,ea,af,k);
                        extra=carry_extra(a,b,sub);
                        /* Direct indexed immediate EA is itself an
                         * addition, with no following operand read
                         * to hide its carry delay. The other sampled
                         * indexed addresses are fixed. */
                        if (mode==1 && af==1)
                            extra+=carry_extra((ea-1)&RT,1,0);
                        if (!k) baseline[af]=second-first-extra;
                        if (second-first!=baseline[af]+extra) {
                            fprintf(stderr,"carry price mismatch op %03o form %u sample %u: a=%012llo b=%012llo expected %llu got %llu\n",
                                    0270+sub*4+mode,af,k,
                                    (unsigned long long)a,(unsigned long long)b,
                                    (unsigned long long)(baseline[af]+extra),
                                    (unsigned long long)(second-first));
                            exit(1);
                        }
                    }
                }
}

static word encoded(int64_t n)
{
    return (word)n & FW;
}

/* Signed two-word integers: 35 low magnitude bits plus redundant
 * sign. Split the exact signed host value using floor division. */
static void signed_pair(int64_t n, word *hi, word *lo)
{
    const int64_t radix = (int64_t)F0;
    int64_t h = n/radix;
    if (n<0 && n%radix) --h;
    *hi = encoded(h);
    *lo = ((word)n&MAG) | (n<0 ? F0 : 0);
}

static void signed_muldiv(void)
{
    static const int64_t values[] = {0,1,-1,3,-3,17,-17,
                                    0777777,-0777777,010000000,-010000000};
    unsigned int group, mode, f, i,j,af,ea;
    int64_t a,b,q,r,n;
    word h,l,oh,ol;
    for (group=0; group<4; ++group)
        for (mode=0; mode<2; ++mode)
            for (f=0; f<(mode ? 1U : 2U); ++f)
                for (i=0; i<sizeof values/sizeof values[0]; ++i)
                    for (j=0; j<sizeof values/sizeof values[0]; ++j) {
                        a=values[i]; b=values[j];
                        if (mode && (b<0 || b>RT)) continue;
                        if (group>=2 && !b) continue;
                        if (group==0 && (a*b < -(int64_t)F0 ||
                                         a*b >= (int64_t)F0)) continue;
                        h=encoded(a); l=012345;
                        if (group==0) { oh=encoded(a*b); ol=l; }
                        else if (group==1) signed_pair(a*b,&oh,&ol);
                        else if (group==2) {
                            oh=encoded(a/b); ol=encoded(a%b);
                        } else {
                            /* Construct a signed dividend from a known
                             * quotient and a remainder with its sign. */
                            q=a; r=(a==0 ? 0 : (a<0)==(b<0) ? 1 : -1);
                            if (b==1 || b==-1) r=0;
                            n=q*b+r;
                            signed_pair(n,&h,&l);
                            oh=encoded(q); ol=encoded(r);
                        }
                        ea=mode ? (unsigned int)b : f ? DATA : 3;
                        for (af=0; af<4; ++af) {
                            cell(1,h,oh,FW); cell(2,l,ol,FW);
                            if (!mode) cell(ea,encoded(b),encoded(b),FW);
                            addressed(mode ? "signed-immediate" :
                                      f ? "signed-core" : "signed-ac",
                                      0220+group*4+mode,1,ea,af,
                                      i*16+j);
                        }
                    }
}

/* Enumerate all valid direct positions, then the representative
 * endpoint/midpoint positions for indexed/indirect combinations.
 * Pointer and data residency are independent. For a rollover with
 * inner indirection the pointer Y increments before dereferencing. */
static void byte_samples(void)
{
    static const unsigned int widths[]={6,7,8,9,18,36};
    unsigned int i,s,p,f,g,outer,inner,op,inc,roll,pos,ptr,addr,y,x;
    unsigned int key,slot;
    word mask,old,bp,next,result,deposit;
    for (i=0;i<sizeof widths/sizeof widths[0];++i) {
        s=widths[i]; mask=((word)1<<s)-1;
        for (op=0133;op<=0137;++op) {
            inc=op<=0134 || op==0136;
            for (p=0;p<=(inc?36:36-s);++p)
                for (f=0;f<2;++f)
                    for (g=0;g<2;++g)
                        for (outer=0;outer<4;++outer)
                            for (inner=0;inner<4;++inner) {
                                if ((outer||inner) && p!=0 &&
                                    p!=(inc?36:36-s) &&
                                    p!=(inc?18:(36-s)/2)) continue;
                                /* IBP changes the pointer itself, not
                                 * its referenced operand. */
                                if (op==0133 && g) continue;
                                ptr=f?DATA:3; addr=g?BYTECORE:010;
                                roll=inc&&p<s;
                                pos=inc?(roll?36-s:p-s):p;
                                y=addr; x=0;
                                if (inner&2) y=INPTR;
                                if (inner&1) { x=6; --y; }
                                bp=((word)p<<30)|((word)s<<24)|
                                   ((word)(inner>>1)<<22)|((word)x<<18)|y;
                                next=inc?((bp&(((word)1<<30)-1))+
                                      roll+((word)pos<<30)):bp;
                                if (x) cell(x,1,1,FW);
                                if (inner&2) {
                                    slot=INPTR+roll;
                                    cell(slot,addr+roll,addr+roll,FW);
                                }
                                addr+=roll;
                                old=0123456701234;
                                deposit=mask^1;
                                result=(op==0136||op==0137)?
                                       (old&~(mask<<pos))|(deposit<<pos):old;
                                cell(ptr,bp,next,FW);
                                if (op!=0133) {
                                    cell(addr,old,result,FW);
                                    if (op==0134||op==0135)
                                        cell(1,0,(old>>pos)&mask,FW);
                                    else cell(1,deposit,deposit,FW);
                                }
                                key=((((s*64+p)*2+f)*2+g)*4+inner);
                                addressed("byte-address",op,op==0133?0:1,
                                          ptr,outer,key);
                            }
        }
    }
}

#ifndef PRICE_OPERANDS_NO_MAIN
int threadmain(int argc,char **argv)
{
    (void)argc; (void)argv;
    debugfp=stderr;
    puts("form\topcode_octal\tparameter\tcontrol_transfer\tticks");
    carry_samples();
    signed_muldiv();
    byte_samples();
    return 0;
}
#endif
