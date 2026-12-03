/* Local 36-bit field selectors with varying widths and positions. */
volatile int __test_exit, fail_id;

struct fields {
    unsigned a:5;
    signed int b:7;
    unsigned c:8;
    unsigned d:16;
};
struct halves { unsigned left:18; signed int right:18; };
static struct fields data[2] = {{17,-31,0213,012345}, {3,7,5,6}};
static struct halves half = {0654321,-123};

static unsigned __attribute__((noinline)) geta(struct fields *p) { return p->a; }
static int __attribute__((noinline)) getb(struct fields *p) { return p->b; }
static unsigned __attribute__((noinline)) getc8(struct fields *p) { return p->c; }
static unsigned __attribute__((noinline)) getd(struct fields *p) { return p->d; }
static void __attribute__((noinline)) seta(struct fields *p,unsigned x) { p->a=x; }
static void __attribute__((noinline)) setb(struct fields *p,int x) { p->b=x; }
static void __attribute__((noinline)) setc8(struct fields *p,unsigned x) { p->c=x; }
static void __attribute__((noinline)) setd(struct fields *p,unsigned x) { p->d=x; }
static unsigned __attribute__((noinline)) getleft(struct halves *p) { return p->left; }
static int __attribute__((noinline)) getright(struct halves *p) { return p->right; }
static void __attribute__((noinline)) setleft(struct halves *p,unsigned x) { p->left=x; }
static void __attribute__((noinline)) setright(struct halves *p,int x) { p->right=x; }
static unsigned __attribute__((noinline)) regfield(struct fields v) { return v.c; }
static int __attribute__((noinline)) regsigned(struct fields v) { return v.b; }
static unsigned __attribute__((noinline)) indexed(struct fields *p,unsigned i) { return p[i].c; }
static unsigned __attribute__((noinline)) staticfield(void) { return data[0].c; }
static void __attribute__((noinline)) staticstore(unsigned x) { data[0].c=x; }

#define CHECK(n, cond) do { if (!(cond)) { fail_id=(n); return 1; } } while (0)
int main(void)
{
    struct fields *p=data;
    fail_id=0;
    CHECK(1,geta(p)==17U && getb(p)==-31 && getc8(p)==0213U && getd(p)==012345U);
    seta(p,037U); CHECK(2,geta(p)==037U && getb(p)==-31);
    setb(p,-63); CHECK(3,getb(p)==-63 && getc8(p)==0213U);
    setc8(p,0377U); CHECK(4,getc8(p)==0377U && getd(p)==012345U);
    setd(p,0177777U); CHECK(5,getd(p)==0177777U && getc8(p)==0377U);
    CHECK(6,regfield(*p)==0377U && regsigned(*p)==-63);
    CHECK(7,indexed(p,1)==5U);
    staticstore(0123U); CHECK(8,staticfield()==0123U && p->a==037U && p->b==-63 && p->d==0177777U);
    CHECK(9,getleft(&half)==0654321U && getright(&half)==-123);
    setleft(&half,0777777U); CHECK(10,getleft(&half)==0777777U && getright(&half)==-123);
    setright(&half,-131071); CHECK(11,getright(&half)==-131071 && getleft(&half)==0777777U);
    CHECK(12,data[1].a==3U && data[1].b==7 && data[1].c==5U && data[1].d==6U);
    return 0;
}
