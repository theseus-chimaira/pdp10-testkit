/* Ordinary aggregate initialization and assignment, not builtin memset.
   Keep the initialized storage observable through a noninlined call. */
volatile int __test_exit, fail_id;
struct b1 { unsigned w[1]; };
struct b2 { unsigned w[2]; };
struct b3 { unsigned w[3]; };
struct b4 { unsigned w[4]; };
struct b5 { unsigned w[5]; };
static struct b3 source3={{17,31,63}}, dest3;
static struct b4 source4={{11,22,33,44}}, dest4;

static int __attribute__((noinline)) check(const unsigned *p,unsigned n)
{
    unsigned i;
    for(i=0;i<n;++i) if(p[i]) return 0;
    return 1;
}
static int __attribute__((noinline)) z1(void)
{ struct b1 a={{0}}; return check(a.w,1); }
static int __attribute__((noinline)) z2(void)
{ struct b2 a={{0}}; return check(a.w,2); }
static int __attribute__((noinline)) z3(void)
{ struct b3 a={{0}}; return check(a.w,3); }
static int __attribute__((noinline)) z4(void)
{ struct b4 a={{0}}; return check(a.w,4); }
static int __attribute__((noinline)) z5(void)
{ struct b5 a={{0}}; return check(a.w,5); }
static void __attribute__((noinline)) c3(struct b3 *p) { dest3=*p; }
static void __attribute__((noinline)) c4(struct b4 *p) { dest4=*p; }

int main(void)
{
    unsigned i;
    fail_id=0;
    if(!z1()) {fail_id=1;return 1;}
    if(!z2()) {fail_id=2;return 1;}
    if(!z3()) {fail_id=3;return 1;}
    if(!z4()) {fail_id=4;return 1;}
    if(!z5()) {fail_id=5;return 1;}
    c3(&source3); c4(&source4);
    for(i=0;i<3;++i) if(dest3.w[i]!=source3.w[i]) {fail_id=6;return 1;}
    for(i=0;i<4;++i) if(dest4.w[i]!=source4.w[i]) {fail_id=7;return 1;}
    return 0;
}
