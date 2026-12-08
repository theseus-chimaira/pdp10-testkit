/* A 36-bit word has four 9-bit fields and two 18-bit fields.
 * Test register extraction, signed extraction, and packed field
 * updates without requiring a particular RTL implementation. */
#define NI __attribute__((noinline))
typedef unsigned char Q;
typedef unsigned int H __attribute__((size(18)));
typedef signed char SQ;
typedef signed int SH __attribute__((size(18)));
unsigned int fail_id;

static Q NI q0(unsigned x) { return (Q)(x >> 27); }
static Q NI q1(unsigned x) { return (Q)(x >> 18); }
static Q NI q2(unsigned x) { return (Q)(x >> 9); }
static Q NI q3(unsigned x) { return (Q)x; }
static H NI h0(unsigned x) { return (H)(x >> 18); }
static H NI h1(unsigned x) { return (H)x; }
static int NI s0(unsigned x) { return (SQ)(x >> 27); }
static int NI s1(unsigned x) { return (SQ)(x >> 18); }
static int NI s2(unsigned x) { return (SQ)(x >> 9); }
static int NI s3(unsigned x) { return (SQ)x; }
static int NI sh0(unsigned x) { return (SH)(x >> 18); }
static int NI sh1(unsigned x) { return (SH)x; }

union fields {
    unsigned word;
    struct { unsigned a:9,b:9,c:9,d:9; } q;
    struct { unsigned a:18,b:18; } h;
};
static unsigned NI update_q(unsigned x,Q q)
{
    union fields f;
    f.word=x;
    f.q.b=q;
    return f.word;
}
static unsigned NI update_h(unsigned x,H h)
{
    union fields f;
    f.word=x;
    f.h.a=h;
    return f.word;
}
static unsigned NI extract_q(unsigned x)
{
    union fields f;
    f.word=x;
    return f.q.a ^ f.q.b ^ f.q.c ^ f.q.d;
}
static unsigned NI extract_h(unsigned x)
{
    union fields f;
    f.word=x;
    return f.h.a ^ f.h.b;
}
static int sx(unsigned x,unsigned bits)
{
    unsigned m=(1U<<bits)-1;
    x &= m;
    return x & (1U<<(bits-1)) ? (int)x-(int)(1U<<bits) : (int)x;
}
#define CHECK(c) do { ++fail_id; if (!(c)) return 1; } while (0)
int main(void)
{
    static const unsigned words[]={0U,0777777777777U,0400000000000U,
        0377777777777U,0123456701234U,0525252525252U,0252525252525U,
        0000000400000U,0000000000400U};
    unsigned i,j;
    for (i=0;i<sizeof(words)/sizeof(words[0]);++i) {
        unsigned x=words[i];
        CHECK(q0(x)==((x>>27)&0777));
        CHECK(q1(x)==((x>>18)&0777));
        CHECK(q2(x)==((x>>9)&0777));
        CHECK(q3(x)==(x&0777));
        CHECK(h0(x)==(x>>18));
        CHECK(h1(x)==(x&0777777));
        CHECK(s0(x)==sx(x>>27,9));
        CHECK(s1(x)==sx(x>>18,9));
        CHECK(s2(x)==sx(x>>9,9));
        CHECK(s3(x)==sx(x,9));
        CHECK(sh0(x)==sx(x>>18,18));
        CHECK(sh1(x)==sx(x,18));
        CHECK(extract_q(x)==(((x>>27)^(x>>18)^(x>>9)^x)&0777));
        CHECK(extract_h(x)==(((x>>18)^x)&0777777));
        for (j=0;j<sizeof(words)/sizeof(words[0]);++j) {
            unsigned y=words[j];
            CHECK(update_q(x,(Q)y)==((x&~(0777U<<18))|((y&0777)<<18)));
            CHECK(update_h(x,(H)y)==((x&0777777)|((y&0777777)<<18)));
        }
    }
    fail_id=0;
    return 0;
}
