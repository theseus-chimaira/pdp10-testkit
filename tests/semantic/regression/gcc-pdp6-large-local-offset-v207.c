/* RH18 symbolic displacement boundary. Use one object so its full
 * extent fits the 18-bit local address space. The runtime base and
 * the raw 18-bit arithmetic oracle are independent of the static
 * address printer's chosen signed displacement spelling. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
union storage {
    unsigned long words[131080];
    unsigned char bytes[524320];
};
volatile union storage data={{1}};
static volatile union storage *volatile root=&data;
static volatile unsigned long *volatile words[3]={
    &data.words[131071],&data.words[131072],&data.words[131073]
};
static volatile unsigned char *volatile bytes[3]={
    &data.bytes[524287],&data.bytes[524288],&data.bytes[524293]
};
static volatile unsigned long index;
static unsigned long NI get(unsigned long n)
{
    switch(n) {
    case 0:return data.words[131071];
    case 1:return data.words[131072];
    default:return data.words[131073];
    }
}
static void NI put(unsigned long n,unsigned long v)
{
    switch(n) {
    case 0:data.words[131071]=v;break;
    case 1:data.words[131072]=v;break;
    default:data.words[131073]=v;break;
    }
}
static unsigned NI getb(unsigned n)
{
    switch(n) {
    case 0:return data.bytes[524287];
    case 1:return data.bytes[524288];
    default:return data.bytes[524293];
    }
}
static void NI putb(unsigned n,unsigned char v)
{
    switch(n) {
    case 0:data.bytes[524287]=v;break;
    case 1:data.bytes[524288]=v;break;
    default:data.bytes[524293]=v;break;
    }
}
int main(void)
{
    unsigned i,j;
    unsigned long base=(unsigned long)root;
    static const unsigned offsets[3]={524287,524288,524293};
    static const unsigned long values[3]={0123456701234UL,0765432107654UL,0400000000001UL};
    fail_id=1;
    if(base+131080UL>01000000UL)return 1;
    for(i=0;i<3;++i) {
        unsigned long addr=base+131071UL+i;
        unsigned long byteaddr=((0331100UL-((offsets[i]%4)*0110000UL))<<18)
                               |(base+offsets[i]/4);
        index=i;
        fail_id=2;
        if((unsigned long)words[index]!=addr)return 1;
        fail_id=3;
        if((unsigned long)bytes[index]!=byteaddr)return 1;
        fail_id=4;
        put(index,values[i]);
        if(*(volatile unsigned long *)addr!=values[i])return 1;
        *(volatile unsigned long *)addr=~values[i];
        if(get(index)!=~values[i])return 1;
        fail_id=5;
        j=offsets[i]%4;
        addr=base+offsets[i]/4;
        *(volatile unsigned long *)addr=values[i];
        putb(index,0567);
        if(*(volatile unsigned long *)addr!=
           ((values[i]&~(0777UL<<(27-9*j)))|(0567UL<<(27-9*j))))return 1;
        if(getb(index)!=0567 || *bytes[index]!=0567)return 1;
    }
    fail_id=0;return 0;
}
