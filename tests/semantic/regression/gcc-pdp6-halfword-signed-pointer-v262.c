/* Signed and unsigned exact16 objects reached by native and packed
 * pointers.  The caller and consumer are separated to retain the
 * dynamic pointer selector. */
typedef signed int S16 __attribute__((size(16)));
typedef unsigned int U16 __attribute__((size(16)));
#define NI __attribute__((noinline))
unsigned int fail_id;
struct packed_s {
    unsigned pre:5;
    S16 a[3];
    unsigned post:4;
} __attribute__((packed));
struct packed_u {
    unsigned pre:5;
    U16 a[3];
    unsigned post:4;
} __attribute__((packed));
static struct packed_s ps;
static struct packed_u pu;
static S16 ns[3];
static U16 nu[3];
static int NI gets16(const S16 *p) { return *p; }
static unsigned NI getu16(const U16 *p) { return *p; }
static int NI getvs16(const volatile S16 *p) { return *p; }
static unsigned NI getvu16(const volatile U16 *p) { return *p; }
static unsigned NI high16(unsigned x) { return (unsigned short)(x >> 18); }
static unsigned NI low16(unsigned x) { return (unsigned short)x; }
#define CHECK(c) do { ++fail_id; if (!(c)) return 1; } while (0)
int main(void)
{
    static const int values[] = {0, 1, 32767, -1, -32768, -1234};
    unsigned i,j;
    ps.pre=027; ps.post=013; pu.pre=025; pu.post=011;
    for (i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        for (j=0;j<3;++j) {
            ns[j]=ps.a[j]=(S16)values[(i+j)%6];
            nu[j]=pu.a[j]=(U16)values[(i+j)%6];
        }
        for (j=0;j<3;++j) {
            int v=values[(i+j)%6];
            unsigned u=(unsigned)v&0177777;
            CHECK(gets16(ns+j)==v);
            CHECK(getu16(nu+j)==u);
            CHECK(getvs16(ns+j)==v);
            CHECK(getvu16(nu+j)==u);
            CHECK(gets16(ps.a+j)==v);
            CHECK(getu16(pu.a+j)==u);
            CHECK(getvs16(ps.a+j)==v);
            CHECK(getvu16(pu.a+j)==u);
        }
        CHECK(ps.pre==027 && ps.post==013);
        CHECK(pu.pre==025 && pu.post==011);
        CHECK(high16(0123456701234U)==0123456);
        CHECK(low16(0123456701234U)==0701234);
    }
    fail_id=0;
    return 0;
}
