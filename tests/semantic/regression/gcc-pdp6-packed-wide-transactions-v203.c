/* Dynamic partial wide fields: all four physical residuals.
 * AAP observes only the marked operation; the independent raw-word
 * oracle includes the complete surrounding object. */
#define NI __attribute__((noinline))
__extension__ typedef unsigned long long uwide;
__extension__ typedef signed long long swide;
volatile unsigned fail_id, phase, selector;
struct single { unsigned before:9; uwide x:45; unsigned after:9; } __attribute__((packed));
struct pair { unsigned before:2; swide x:70; unsigned after:27; } __attribute__((packed));
struct sr { unsigned head; struct single a[4]; unsigned tail; };
struct pr { unsigned head; struct pair a[4]; unsigned tail; };
union ss { struct sr r; unsigned long raw[9]; };
union ps { struct pr r; unsigned long raw[13]; };
volatile union ss watch_scalar;
volatile union ps watch_pair;
static volatile uwide scalar_value = 0123456701234567ULL;
static volatile swide pair_value = -012345670123456701234LL;

static uwide NI put_s(unsigned i,uwide x) { return watch_scalar.r.a[i].x=x; }
static uwide NI get_s(unsigned i) { return watch_scalar.r.a[i].x; }
static swide NI put_p(unsigned i,swide x) { return watch_pair.r.a[i].x=x; }
static swide NI get_p(unsigned i) { return watch_pair.r.a[i].x; }

static void insert(unsigned long *w,unsigned pos,unsigned width,unsigned long value)
{
    unsigned b;
    for(b=0;b<width;++b) {
        unsigned n=pos+b;
        unsigned long mask=1UL<<(35-n%36);
        if((value>>(width-1-b))&1UL)w[n/36]|=mask;
        else w[n/36]&=~mask;
    }
}

int main(void)
{
    unsigned i,j;
    unsigned long w[13];
    uwide s,got;
    swide p,gotp;
    fail_id=1;
    if(sizeof(struct sr)!=36 || sizeof(struct pr)!=52)return 1;
    for(i=0;i<4;++i) {
        selector=i;s=scalar_value;p=pair_value;
        for(j=0;j<9;++j)watch_scalar.raw[j]=w[j]=0123456701234UL+j;
        insert(w,45+63*i,9,0123UL);
        insert(w,54+63*i,36,0456701234567UL);
        phase=1;got=put_s(selector,s);phase=0;
        fail_id=2;
        if(got!=s)return 1;
        for(j=0;j<9;++j)if(w[j]!=watch_scalar.raw[j])return 1;
        phase=2;got=get_s(selector);phase=0;
        if(got!=s)return 1;
        for(j=0;j<13;++j)watch_pair.raw[j]=w[j]=0765432107654UL-j;
        insert(w,38+99*i,34,0177765432107UL);
        insert(w,72+99*i,36,0654321076544UL);
        phase=3;gotp=put_p(selector,p);phase=0;
        fail_id=3;
        if(gotp!=p)return 1;
        for(j=0;j<13;++j)if(w[j]!=watch_pair.raw[j])return 1;
        phase=4;gotp=get_p(selector);phase=0;
        if(gotp!=p)return 1;
    }
    fail_id=0;return 0;
}
