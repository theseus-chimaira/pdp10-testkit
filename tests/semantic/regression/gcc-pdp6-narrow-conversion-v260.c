/* Exercise conversions across logical precisions within QI and HI.
 * Do not assume that padding in an independent scalar word is zero.
 * Packed neighbors, in contrast, must not be changed by a store.
 */
#define NI __attribute__((noinline))
unsigned int fail_id;
static unsigned char uc;
static signed char sc;
static unsigned short uh;
static signed short sh;
static volatile unsigned char vuc;
static volatile signed char vsc;
static volatile unsigned short vuh;
static volatile signed short vsh;
static unsigned short halves[4];
static volatile unsigned short vhalves[4];
static unsigned char bytes[8];
static volatile unsigned char vbytes[8];

#define TYPES(n) \
typedef unsigned int U##n __attribute__((size(n))); \
typedef signed int S##n __attribute__((size(n))); \
static U##n u##n; static S##n s##n; \
static void NI stores##n(unsigned int x){u##n=(U##n)x;s##n=(S##n)x;} \
static unsigned int NI get_u##n(void){return u##n;} \
static int NI get_s##n(void){return s##n;} \
static void NI convert##n(void){uc=(unsigned char)s##n;sc=(signed char)u##n; \
  uh=(unsigned short)s##n;sh=(signed short)u##n; \
  vuc=(unsigned char)s##n;vsc=(signed char)u##n; \
  vuh=(unsigned short)s##n;vsh=(signed short)u##n;} \
static void NI regconvert##n(unsigned int x){ \
  uc=(unsigned char)(S##n)x;sc=(signed char)(U##n)x; \
  uh=(unsigned short)(S##n)x;sh=(signed short)(U##n)x; \
  vuc=(unsigned char)(S##n)x;vsc=(signed char)(U##n)x; \
  vuh=(unsigned short)(S##n)x;vsh=(signed short)(U##n)x;}

TYPES(6)
TYPES(7)
TYPES(8)
TYPES(9)
TYPES(16)
TYPES(18)

static unsigned int sx(unsigned int x,unsigned int n)
{
    unsigned int m=(1U<<n)-1U;
    unsigned int b=1U<<(n-1);
    return ((x&m)^b)-b;
}
#define CHECK(c) do { ++fail_id; if(!(c))return 1; } while(0)
#define RESULTS(n) do { \
    CHECK(uc==(s&0777)); CHECK((unsigned int)sc==sx(u,9)); \
    CHECK(uh==(s&0777777)); CHECK((unsigned int)sh==sx(u,18)); \
    CHECK(vuc==(s&0777)); CHECK((unsigned int)vsc==sx(u,9)); \
    CHECK(vuh==(s&0777777)); CHECK((unsigned int)vsh==sx(u,18)); \
} while(0)
#define RUN(n) do { \
    unsigned int u=x&((1U<<(n))-1U),s=sx(x,n); \
    stores##n(x);CHECK(get_u##n()==u);CHECK((unsigned int)get_s##n()==s); \
    convert##n(); RESULTS(n); regconvert##n(x); RESULTS(n); \
} while(0)

static unsigned short NI high(unsigned int x){return (unsigned short)(x>>18);}
static unsigned short NI low(unsigned int x){return (unsigned short)x;}
static unsigned int NI insert(unsigned int x,unsigned int y)
{
    return ((unsigned int)high(x)<<18)|low(y);
}
static void NI put_halves(unsigned int x)
{
    halves[0]=high(x);halves[1]=low(x);
    vhalves[0]=high(x);vhalves[1]=low(x);
}
static void NI clear_left(void){halves[0]=0;vhalves[0]=0;}
static void NI clear_right(void){halves[1]=0;vhalves[1]=0;}
static void NI put_bytes(unsigned int x)
{
    bytes[0]=x>>27;bytes[1]=x>>18;bytes[2]=x>>9;bytes[3]=x;
    vbytes[0]=x>>27;vbytes[1]=x>>18;vbytes[2]=x>>9;vbytes[3]=x;
}
static void NI clear_byte(unsigned int i){bytes[i]=0;vbytes[i]=0;}

int main(void)
{
    static const unsigned int values[]={
        0,1,037,040,077,0100,0177,0200,0377,0400,0777,01000,
        037777,040000,0177777,0200000,0400000,0777777,
        0123456701234U,0777777777777U,0400000000000U
    };
    unsigned int i,j,x;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i){
        x=values[i];
        RUN(6);RUN(7);RUN(8);RUN(9);RUN(16);RUN(18);
        CHECK(high(x)==(x>>18));CHECK(low(x)==(x&0777777));
        CHECK(insert(x,~x)==((x&0777777000000U)|(~x&0777777)));
        put_halves(x);
        CHECK(halves[0]==(x>>18)&&halves[1]==(x&0777777));
        CHECK(vhalves[0]==(x>>18)&&vhalves[1]==(x&0777777));
        clear_left();CHECK(halves[0]==0&&halves[1]==(x&0777777));
        CHECK(vhalves[0]==0&&vhalves[1]==(x&0777777));
        put_halves(x);clear_right();
        CHECK(halves[0]==(x>>18)&&halves[1]==0);
        CHECK(vhalves[0]==(x>>18)&&vhalves[1]==0);
        for(j=0;j<4;++j){
            unsigned int k;
            put_bytes(x);clear_byte(j);
            for(k=0;k<4;++k){
                unsigned int e=k==j?0:(x>>(27-9*k))&0777;
                CHECK(bytes[k]==e);CHECK(vbytes[k]==e);
            }
        }
    }
    fail_id=0;
    return 0;
}
