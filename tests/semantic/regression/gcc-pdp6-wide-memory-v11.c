/* Ordinary 71-bit arithmetic with memory and constant operands.
 * Expected values are computed independently modulo 2^71. */
volatile int __test_exit, fail_id;
typedef unsigned long long wide;
static wide words[4]={17ULL,0400000000021ULL,0377777777777ULL,63ULL};
static wide result[3]={5ULL,0ULL,7ULL};
static double doubles[3]={1.0,2.0,4.0};

static wide __attribute__((noinline)) addmem(wide a,wide *p) { return a+*p; }
static wide __attribute__((noinline)) submem(wide a,wide *p) { return a-*p; }
static wide __attribute__((noinline)) mulmem(wide a,wide *p) { return a**p; }
static wide __attribute__((noinline)) divmem(wide a,wide *p) { return a/ *p; }
static wide __attribute__((noinline)) modmem(wide a,wide *p) { return a% *p; }
static wide __attribute__((noinline)) addstatic(wide a) { return a+words[2]; }
static wide __attribute__((noinline)) substatic(wide a) { return a-words[2]; }
static wide __attribute__((noinline)) addindex(wide a,wide *p) { return a+p[1]; }
static wide __attribute__((noinline)) loadpair(wide *p) { return p[1]; }
static void __attribute__((noinline)) storepair(wide *p,wide a) { p[1]=a; }
static wide __attribute__((noinline)) addsmall(wide a) { return a+7ULL; }
static wide __attribute__((noinline)) addlarge(wide a) { return a+040000000000000003ULL; }
static wide __attribute__((noinline)) sublarge(wide a) { return a-040000000000000003ULL; }
static double __attribute__((noinline)) loadfloat(double *p) { return p[1]; }
static void __attribute__((noinline)) storefloat(double *p,double a) { p[1]=a; }

#define CHECK(n, cond) do { if (!(cond)) { fail_id=(n); return 1; } } while (0)
int main(void)
{
    wide a=loadpair(words);
    wide *p=words+2;
    fail_id=0;
    CHECK(1,a==0400000000021ULL);
    CHECK(2,addmem(a,p)==01000000000020ULL);
    CHECK(3,submem(a,p)==022ULL);
    CHECK(4,mulmem(a,p)==0200000000007777777777757ULL);
    CHECK(5,divmem(a,p)==1ULL && modmem(a,p)==022ULL);
    CHECK(6,addstatic(a)==01000000000020ULL && substatic(a)==022ULL);
    CHECK(7,addindex(a,words+1)==01000000000020ULL);
    storepair(result,a);CHECK(8,loadpair(result)==a && result[0]==5ULL && result[2]==7ULL);
    CHECK(9,addsmall(a)==0400000000030ULL);
    CHECK(10,addlarge(a)==040000400000000024ULL);
    CHECK(11,sublarge(a)==0377777740000400000000016ULL);
    CHECK(12,words[0]==17ULL && words[3]==63ULL && *p==0377777777777ULL);
    CHECK(13,loadfloat(doubles)==2.0);
    storefloat(doubles,8.0);CHECK(14,loadfloat(doubles)==8.0 && doubles[0]==1.0 && doubles[2]==4.0);
    return 0;
}
