/* Full-word live-result increment/decrement and expansion guards. */
volatile int __test_exit, fail_id;
static unsigned words[4] = {17U, 31U, 63U, 95U};
static volatile unsigned volatile_word = 41U;
static unsigned char narrow = 0777U;
static int signed_word = -2;

static unsigned __attribute__((noinline)) inc(unsigned *p) { return ++*p; }
static unsigned __attribute__((noinline)) dec(unsigned *p) { return --*p; }
static unsigned __attribute__((noinline)) postinc(unsigned *p) { return (*p)++; }
static unsigned __attribute__((noinline)) postdec(unsigned *p) { return (*p)--; }
static unsigned __attribute__((noinline)) indexed(unsigned *p, unsigned i)
{ return ++p[i]; }
static unsigned __attribute__((noinline)) address_live(unsigned *p)
{
    unsigned n = ++*p;
    return n + p[1];
}
static unsigned __attribute__((noinline)) two_results(unsigned *p, unsigned *q)
{
    unsigned a = ++*p;
    unsigned b = --*q;
    return a + b;
}
static unsigned __attribute__((noinline)) volinc(volatile unsigned *p)
{ return ++*p; }
static unsigned __attribute__((noinline)) byteinc(unsigned char *p)
{ return ++*p; }
static int __attribute__((noinline)) sinc(int *p) { return ++*p; }

#define CHECK(n, cond) do { if (!(cond)) { fail_id=(n); return 1; } } while (0)
int main(void)
{
    unsigned *p = words + 1;
    fail_id = 0;
    CHECK(1, inc(p) == 32U && *p == 32U);
    CHECK(2, dec(p) == 31U && *p == 31U);
    *p = ~0U;
    CHECK(3, inc(p) == 0U && *p == 0U);
    CHECK(4, dec(p) == ~0U && *p == ~0U);
    *p = 31U;
    CHECK(5, postinc(p) == 31U && *p == 32U);
    CHECK(6, postdec(p) == 32U && *p == 31U);
    CHECK(7, indexed(words, 2U) == 64U && words[2] == 64U);
    CHECK(8, address_live(p) == 96U && *p == 32U && p[1] == 64U);
    CHECK(9, two_results(p, p+1) == 96U && *p == 33U && p[1] == 63U);
    CHECK(10, two_results(p, p) == 67U && *p == 33U);
    CHECK(11, volinc(&volatile_word) == 42U && volatile_word == 42U);
    CHECK(12, byteinc(&narrow) == 0U && narrow == 0U);
    CHECK(13, sinc(&signed_word) == -1 && signed_word == -1);
    CHECK(14, words[0] == 17U && words[3] == 95U);
    return 0;
}
