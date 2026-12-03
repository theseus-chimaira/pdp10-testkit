/* Ordinary memory-only and both-result word operations. Keep the
 * pointed-to objects nonvolatile so combine can legally fuse accesses.
 * Distinct neighboring words guard against accidental address changes. */
volatile int __test_exit, fail_id;
static unsigned words[3] = {17U, 31U, 63U};
static float floats[3] = {1.0f, 4.0f, 8.0f};

#define BOTH(name, type, expression) \
static type __attribute__((noinline)) name(type *p,type a) \
{ return *p = (expression); }
#define MEMORY(name, type, expression) \
static void __attribute__((noinline)) name(type *p,type a) \
{ *p = (expression); }
BOTH(addb,unsigned,a+*p)
BOTH(subb,unsigned,a-*p)
BOTH(andb,unsigned,a&*p)
BOTH(iorb,unsigned,a|*p)
BOTH(xorb,unsigned,a^*p)
MEMORY(addm,unsigned,a+*p)
MEMORY(subm,unsigned,a-*p)
MEMORY(andm,unsigned,a&*p)
MEMORY(iorm,unsigned,a|*p)
MEMORY(xorm,unsigned,a^*p)
BOTH(faddb,float,a+*p)
BOTH(fsubb,float,a-*p)
BOTH(fmulb,float,a**p)
BOTH(fdivb,float,a/ *p)
MEMORY(faddm,float,a+*p)
MEMORY(fsubm,float,a-*p)
MEMORY(fmulm,float,a**p)
MEMORY(fdivm,float,a/ *p)

static unsigned __attribute__((noinline)) inc(unsigned *p) { return ++*p; }
static unsigned __attribute__((noinline)) dec(unsigned *p) { return --*p; }
static void __attribute__((noinline)) incm(unsigned *p) { ++*p; }
static void __attribute__((noinline)) decm(unsigned *p) { --*p; }

#define CHECK(n, cond) do { if (!(cond)) { fail_id=(n); return 1; } } while (0)
int main(void)
{
    unsigned *p=words+1;
    float *q=floats+1;
    fail_id=0;
    CHECK(1,addb(p,9U)==40U && *p==40U);
    CHECK(2,subb(p,100U)==60U && *p==60U);
    CHECK(3,andb(p,017U)==12U && *p==12U);
    CHECK(4,iorb(p,020U)==28U && *p==28U);
    CHECK(5,xorb(p,010U)==20U && *p==20U);
    addm(p,10U);CHECK(6,*p==30U);
    subm(p,40U);CHECK(7,*p==10U);
    andm(p,06U);CHECK(8,*p==2U);
    iorm(p,040U);CHECK(9,*p==34U);
    xorm(p,02U);CHECK(10,*p==32U);
    CHECK(11,inc(p)==33U && *p==33U);
    CHECK(12,dec(p)==32U && *p==32U);
    incm(p);CHECK(13,*p==33U);decm(p);CHECK(14,*p==32U);
    CHECK(15,words[0]==17U && words[2]==63U);
    CHECK(16,faddb(q,4.0f)==8.0f && *q==8.0f);
    CHECK(17,fsubb(q,12.0f)==4.0f && *q==4.0f);
    CHECK(18,fmulb(q,2.0f)==8.0f && *q==8.0f);
    CHECK(19,fdivb(q,16.0f)==2.0f && *q==2.0f);
    faddm(q,2.0f);CHECK(20,*q==4.0f);
    fsubm(q,8.0f);CHECK(21,*q==4.0f);
    fmulm(q,2.0f);CHECK(22,*q==8.0f);
    fdivm(q,16.0f);CHECK(23,*q==2.0f);
    CHECK(24,floats[0]==1.0f && floats[2]==8.0f);
    return 0;
}
