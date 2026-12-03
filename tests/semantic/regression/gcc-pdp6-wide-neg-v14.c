/* Normalized 71-bit NEG and small negative constant arithmetic. */
volatile int __test_exit, fail_id;
typedef long long wide;
typedef unsigned long long uwide;
static wide words[4]={17LL,0400000000021LL,-0400000000000LL,63LL};
static volatile wide sink;

static wide __attribute__((noinline)) negr(wide a) { return -a; }
static wide __attribute__((noinline)) negm(wide *p) { return -*p; }
static wide __attribute__((noinline)) negidx(wide *p) { return -p[1]; }
static wide __attribute__((noinline)) negglobal(void) { return -words[2]; }
static uwide __attribute__((noinline)) negu(uwide a) { return -a; }
static wide __attribute__((noinline)) addneg(wide a) { return a+(-7LL); }
static wide __attribute__((noinline)) addedge(wide a) { return a+(-0777777LL); }
static wide __attribute__((noinline)) subneg(wide a) { return a-(-7LL); }
static wide __attribute__((noinline)) mulneg(wide a) { return a*(-7LL); }
static wide __attribute__((noinline)) divneg(wide a) { return a/(-7LL); }
static wide __attribute__((noinline)) remneg(wide a) { return a%(-7LL); }
static wide __attribute__((noinline)) smallneg(void) { return -0777777LL; }
static wide __attribute__((noinline)) zero(void) { return 0LL; }
static wide __attribute__((noinline)) addcarry(wide a) { return a+7LL; }
static wide __attribute__((noinline)) negkeep(wide a,wide b)
{ sink=a; return -a+b; }

#define CHECK(n, cond) do { if (!(cond)) { fail_id=(n); return 1; } } while (0)
int main(void)
{
    wide a=words[1];
    fail_id=0;
    CHECK(1,negr(0LL)==0LL && negr(1LL)==-1LL && negr(-1LL)==1LL);
    CHECK(2,negr(a)==-0400000000021LL);
    CHECK(3,negm(words+2)==0400000000000LL);
    CHECK(4,negidx(words)==-0400000000021LL && negglobal()==0400000000000LL);
    CHECK(5,negu(1ULL)==~0ULL && negu(~0ULL)==1ULL);
    CHECK(6,addneg(a)==0400000000012LL && addneg(3LL)==-4LL);
    CHECK(7,addedge(0777777LL)==0LL && addedge(0LL)==-0777777LL);
    CHECK(8,subneg(-3LL)==4LL && mulneg(13LL)==-91LL);
    CHECK(9,divneg(100LL)==-14LL && remneg(100LL)==2LL);
    CHECK(10,divneg(-100LL)==14LL && remneg(-100LL)==-2LL);
    CHECK(11,smallneg()==-0777777LL && zero()==0LL);
    CHECK(12,addcarry(0377777777777LL)==0400000000006LL);
    CHECK(13,negkeep(a,3LL)==-0400000000016LL && sink==a);
    CHECK(14,words[0]==17LL && words[1]==a && words[2]==-0400000000000LL && words[3]==63LL);
    return 0;
}
