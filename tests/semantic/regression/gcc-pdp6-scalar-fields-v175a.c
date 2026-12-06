/* Low-field updates must preserve all other bits in a full word. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, observed, expected;
static unsigned word;
static volatile unsigned vword;
static void NI qmask(unsigned x) { word=(word&~0777U)|(x&0777U); }
static void NI hmask(unsigned x) { word=(word&~0777777U)|(x&0777777U); }
static void NI vqmask(unsigned x) { vword=(vword&~0777U)|(x&0777U); }
static void NI vhmask(unsigned x) { vword=(vword&~0777777U)|(x&0777777U); }
static unsigned NI stackmask(unsigned y,unsigned x) {
    volatile unsigned w=y;
    w=(w&~0777U)|(x&0777U);
    return w;
}
union overlay { unsigned w; struct { unsigned high:27; unsigned low:9; } b; };
static union overlay u;
static void NI bitstore(unsigned x) { u.b.low=x; }
static unsigned NI bitread(void) { return u.w; }
int main(void)
{
    static const unsigned a[]={0,1,0777,01000,0777777,01000000,0777777777777U,0123456701234U};
    unsigned i,j,x,y;
    for(i=0;i<sizeof(a)/sizeof(a[0]);++i)
        for(j=0;j<sizeof(a)/sizeof(a[0]);++j) {
            input=a[i];x=input;input=a[j];y=input;
            fail_id=1;word=y;qmask(x);observed=word;expected=(y&~0777U)|(x&0777U);
            if(observed!=expected)return 1;
            fail_id=2;word=y;hmask(x);observed=word;expected=(y&~0777777U)|(x&0777777U);
            if(observed!=expected)return 1;
            fail_id=3;vword=y;vqmask(x);observed=vword;expected=(y&~0777U)|(x&0777U);
            if(observed!=expected)return 1;
            fail_id=4;vword=y;vhmask(x);observed=vword;expected=(y&~0777777U)|(x&0777777U);
            if(observed!=expected)return 1;
            fail_id=5;observed=stackmask(y,x);expected=(y&~0777U)|(x&0777U);
            if(observed!=expected)return 1;
            fail_id=6;u.w=y;bitstore(x);observed=bitread();expected=(y&~0777U)|(x&0777U);
            if(observed!=expected)return 1;
        }
    fail_id=0;return 0;
}
