/* Native byte pointers and null-derived offsets must count the entire
 * storage occupied by a multiword scalar, not just its address unit. */
#include <stddef.h>
#define CHECK(n,c) do { fail_id=(n); if (!(c)) return (n); } while (0)
#define NI __attribute__((noinline))
#define OFFSET(T,M) ((unsigned char *)&((T *)0)->M-(unsigned char *)0)
struct df_row { unsigned char pre; double value; unsigned char post; };
struct di_row { unsigned char pre; long long value; unsigned char post; };
struct pair_row { double a; double b; unsigned char post; };
struct outer { unsigned long pre; struct df_row r[2]; unsigned char post; };
static struct df_row df={13,1.0,7};
static struct di_row di={17,12345LL,11};
static struct pair_row pair={1.0,-1.0,19};
static struct outer outer={1,{{2,0.5,23},{3,-0.5,29}},31};
static unsigned char *volatile dp=&df.post, *volatile ip=&di.post;
static unsigned char *volatile pp=&pair.post, *volatile np=&outer.r[1].post;
static volatile int offsets[]={offsetof(struct df_row,post),OFFSET(struct df_row,post),
    offsetof(struct di_row,post),OFFSET(struct di_row,post),offsetof(struct pair_row,post),
    offsetof(struct outer,r[1].post),offsetof(struct outer,post)};
static const int expected[]={12,12,12,12,16,32,36};
volatile unsigned fail_id, vi;
static unsigned NI load(unsigned char *p) { return *p; }
static void NI store(unsigned char *p,unsigned char v) { *p=v; }
static unsigned char *NI addr_df(struct df_row *p) { return &p->post; }
static unsigned char *NI addr_di(struct di_row *p) { return &p->post; }
static unsigned char *NI addr_outer(struct outer *p,unsigned i) { return &p->r[i].post; }
int main(void)
{
    unsigned i;
    for (i=0;i<sizeof expected/sizeof expected[0];++i) {
        vi=i; CHECK(1,offsets[vi]==expected[i]);
    }
    CHECK(2,load(dp)==7 && load(ip)==11 && load(pp)==19 && load(np)==29);
    CHECK(3,load(addr_df(&df))==7 && load(addr_di(&di))==11);
    vi=1; CHECK(4,load(addr_outer(&outer,vi))==29);
    store(dp,71); store(ip,73); store(pp,79); store(addr_outer(&outer,vi),83);
    CHECK(5,df.post==71 && di.post==73 && pair.post==79 && outer.r[1].post==83);
    CHECK(6,df.pre==13 && df.value==1.0 && di.pre==17 && di.value==12345LL);
    CHECK(7,pair.a==1.0 && pair.b==-1.0 && outer.r[0].post==23 && outer.r[1].value==-0.5 && outer.post==31);
    fail_id=0; return 0;
}
