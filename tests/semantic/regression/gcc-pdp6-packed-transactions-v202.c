/* Each marked interval contains exactly one dynamic packed access.
 * The external AAP observer checks the requested physical words.
 * Check values and neighboring bits independently of that observer. */
#define NI __attribute__((noinline))
__extension__ typedef unsigned long long wide;
volatile unsigned fail_id, phase, selector;
struct single { unsigned before:9; unsigned long x; unsigned after:18; } __attribute__((packed));
struct pair { unsigned before:9; wide x; unsigned after:18; } __attribute__((packed));
struct sr { unsigned head; struct single a[4]; unsigned tail; };
struct pr { unsigned head; struct pair a[4]; unsigned tail; };
union ss { struct sr r; unsigned long raw[9]; };
union ps { struct pr r; unsigned long raw[13]; };
volatile union ss watch_scalar;
volatile union ps watch_pair;
static volatile unsigned long scalar_value = 0765432101234UL;
static volatile wide pair_value = 012345670123456701234ULL;
union limbs { wide x; unsigned long w[2]; };

static void NI put_s(unsigned i,unsigned long x) { watch_scalar.r.a[i].x=x; }
static unsigned long NI get_s(unsigned i) { return watch_scalar.r.a[i].x; }
static void NI put_p(unsigned i,wide x) { watch_pair.r.a[i].x=x; }
static wide NI get_p(unsigned i) { return watch_pair.r.a[i].x; }

static void insert(unsigned long *w,unsigned pos,unsigned long value)
{
    unsigned b;
    for(b=0;b<36;++b) {
        unsigned n=pos+b;
        unsigned long mask=1UL<<(35-n%36);
        if((value>>(35-b))&1UL)w[n/36]|=mask;
        else w[n/36]&=~mask;
    }
}

int main(void)
{
    unsigned i,j;
    unsigned long s,got,w[13];
    wide p,gotp;
    union limbs bits;
    fail_id=1;
    if(sizeof(struct sr)!=36 || sizeof(struct pr)!=52)return 1;
    for(i=0;i<4;++i) {
        selector=i;s=scalar_value;p=pair_value;
        for(j=0;j<9;++j)watch_scalar.raw[j]=w[j]=0123456701234UL+j;
        insert(w,45+63*i,s);
        phase=1;put_s(selector,s);phase=0;
        fail_id=2;
        for(j=0;j<9;++j)if(w[j]!=watch_scalar.raw[j])return 1;
        phase=2;got=get_s(selector);phase=0;
        if(got!=s)return 1;
        for(j=0;j<13;++j)watch_pair.raw[j]=w[j]=0765432107654UL-j;
        bits.x=p;
        insert(w,45+99*i,bits.w[0]);
        insert(w,81+99*i,bits.w[1]);
        phase=3;put_p(selector,p);phase=0;
        fail_id=3;
        for(j=0;j<13;++j)if(w[j]!=watch_pair.raw[j])return 1;
        phase=4;gotp=get_p(selector);phase=0;
        if(gotp!=p)return 1;
    }
    fail_id=0;return 0;
}
