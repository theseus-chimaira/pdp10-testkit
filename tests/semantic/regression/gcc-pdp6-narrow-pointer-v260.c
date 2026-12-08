/* Truncation must use the selected halfword, not the physical word
 * at the containing address. Widening within QI/HI uses precision. */
#define NI __attribute__((noinline))
unsigned int fail_id;
typedef signed int S6 __attribute__((size(6)));
typedef unsigned int U6 __attribute__((size(6)));
typedef signed int S7 __attribute__((size(7)));
typedef unsigned int U7 __attribute__((size(7)));
typedef signed int S8 __attribute__((size(8)));
typedef unsigned int U8 __attribute__((size(8)));
typedef signed int S16 __attribute__((size(16)));
typedef unsigned int U16 __attribute__((size(16)));
static signed short hs[4];
static unsigned short hu[4];
static volatile signed short vs[4];
static volatile unsigned short vu[4];
static volatile S6 s6;
static volatile U6 u6;
static volatile S16 s16;
static volatile U16 u16;
static unsigned char NI cut_s(const signed short *p){return (unsigned char)*p;}
static signed char NI cut_u(const unsigned short *p){return (signed char)*p;}
static unsigned char NI cut_vs(const volatile signed short *p){return (unsigned char)*p;}
static signed char NI cut_vu(const volatile unsigned short *p){return (signed char)*p;}
static unsigned char NI cut_local(unsigned int x)
{
    volatile signed short h=(signed short)x;
    return (unsigned char)h;
}
static unsigned int NI chain_s6(unsigned int x){return (unsigned char)(S7)(S6)x;}
static unsigned int NI chain_u6(unsigned int x){return (unsigned char)(S7)(U6)x;}
static unsigned int NI chain_s7(unsigned int x){return (unsigned char)(S8)(S7)x;}
static unsigned int NI chain_u7(unsigned int x){return (unsigned char)(S8)(U7)x;}
static unsigned int NI chain_s8(unsigned int x){return (unsigned char)(S8)x;}
static unsigned int NI chain_u8(unsigned int x){return (unsigned char)(U8)x;}
static unsigned int NI read_s6(void){return (unsigned char)s6;}
static unsigned int NI read_u6(void){return (unsigned char)u6;}
static unsigned int NI read_s16(void){return (unsigned short)s16;}
static unsigned int NI read_u16(void){return (unsigned short)u16;}
static unsigned int sx(unsigned int x,unsigned int n)
{
    unsigned int b=1U<<(n-1);
    return ((x&((1U<<n)-1U))^b)-b;
}
#define CHECK(c) do { ++fail_id; if(!(c))return 1; } while(0)
int main(void)
{
    unsigned int i,j,x;
    static const unsigned int vals[]={0,1,037,040,077,0100,0177,0200,
        0377,0400,0777,01000,037777,040000,0177777,0200000,0400000,
        0777777,0123456701234U,0777777777777U};
    for(i=0;i<sizeof(vals)/sizeof(vals[0]);++i){
        x=vals[i];
        for(j=0;j<4;++j){
            unsigned int y=x^(0123456U*j);
            hs[j]=(signed short)y;hu[j]=(unsigned short)y;
            vs[j]=(signed short)y;vu[j]=(unsigned short)y;
        }
        for(j=0;j<4;++j){
            unsigned int y=x^(0123456U*j);
            CHECK(cut_s(hs+j)==(y&0777));
            CHECK((unsigned int)cut_u(hu+j)==sx(y,9));
            CHECK(cut_vs(vs+j)==(y&0777));
            CHECK((unsigned int)cut_vu(vu+j)==sx(y,9));
        }
        CHECK(cut_local(x)==(x&0777));
        CHECK(chain_s6(x)==(sx(x,6)&0777));
        CHECK(chain_u6(x)==(x&077));
        CHECK(chain_s7(x)==(sx(x,7)&0777));
        CHECK(chain_u7(x)==(x&0177));
        CHECK(chain_s8(x)==(sx(x,8)&0777));
        CHECK(chain_u8(x)==(x&0377));
        s6=(S6)x;u6=(U6)x;s16=(S16)x;u16=(U16)x;
        CHECK(read_s6()==(sx(x,6)&0777));
        CHECK(read_u6()==(x&077));
        CHECK(read_s16()==(sx(x,16)&0777777));
        CHECK(read_u16()==(x&0177777));
    }
    fail_id=0;
    return 0;
}
