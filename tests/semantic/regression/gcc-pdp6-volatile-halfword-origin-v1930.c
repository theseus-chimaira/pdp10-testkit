/* V1930: V202 physical-word policy, direct declaration halfword loads.
 * Mark only the scalar read. Check the same value through a by-value
 * parameter outside the marked interval, without observing stack slots.
 */
#define NI __attribute__((noinline))
__extension__ typedef unsigned long long wide;
volatile unsigned fail_id, phase, selector, __test_exit;
struct single { unsigned before:9; unsigned long x; signed int after:18; } __attribute__((packed));
struct pair { unsigned before:9; wide x; unsigned after:18; } __attribute__((packed));
struct sr { unsigned head; struct single a[4]; unsigned tail; };
struct pr { unsigned head; struct pair a[4]; unsigned tail; };
union ss { struct sr r; unsigned long raw[9]; };
union ps { struct pr r; unsigned long raw[13]; };
volatile union ss watch_scalar;
volatile union ps watch_pair;

static int NI get_s(unsigned i) { return watch_scalar.r.a[i].after; }
static unsigned NI get_p(unsigned i) { return watch_pair.r.a[i].after; }
static int NI arg_s(volatile struct sr r, unsigned i) { return r.a[i].after; }
static unsigned NI arg_p(volatile struct pr r, unsigned i) { return r.a[i].after; }

/* Write the field's bits into an independent physical representation. */
static void insert(unsigned long *w, unsigned pos, unsigned value)
{
    unsigned b;
    for(b=0;b<18;++b) {
        unsigned n=pos+b;
        unsigned long mask=1UL<<(35-n%36);
        if((value>>(17-b))&1UL)w[n/36]|=mask;
        else w[n/36]&=~mask;
    }
}

int main(void)
{
    static const unsigned patterns[]={0,1,0777,01000,0377777,0400000,0777777};
    unsigned i,j,k,v,got;
    int s,sgot;
    unsigned long a[9],b[13];
    fail_id=1;
    if(sizeof(struct sr)!=36 || sizeof(struct pr)!=52)return 1;
    for(k=0;k<sizeof(patterns)/sizeof(patterns[0]);++k) {
        v=patterns[k];
        s=(int)v;
        if(v&0400000U)s-=01000000;
        for(i=0;i<4;++i) {
            selector=i;
            for(j=0;j<9;++j)a[j]=0123456701234UL+j;
            for(j=0;j<13;++j)b[j]=0765432107654UL-j;
            insert(a,81+63*i,v);
            insert(b,117+99*i,v);
            for(j=0;j<9;++j)watch_scalar.raw[j]=a[j];
            for(j=0;j<13;++j)watch_pair.raw[j]=b[j];
            fail_id=2;
            phase=1;sgot=get_s(selector);phase=0;
            if(sgot!=s || arg_s(watch_scalar.r,i)!=s)return 1;
            fail_id=3;
            phase=2;got=get_p(selector);phase=0;
            if(got!=v || arg_p(watch_pair.r,i)!=v)return 1;
            fail_id=4;
            for(j=0;j<9;++j)if(watch_scalar.raw[j]!=a[j])return 1;
            for(j=0;j<13;++j)if(watch_pair.raw[j]!=b[j])return 1;
        }
    }
    fail_id=0;
    return 0;
}
