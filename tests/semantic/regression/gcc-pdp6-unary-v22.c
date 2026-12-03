/* Ordinary word unary operations, including live memory results. */
volatile int __test_exit, fail_id;
static unsigned u[3] = { 0123456U, 0765432U, 0654321U };
static int s[3] = { 19, -37, 61 };
static float f[3] = { 1.0f, -2.5f, 4.0f };

static unsigned __attribute__((noinline)) inv(unsigned *p) { return (*p = ~*p); }
static unsigned __attribute__((noinline)) inv_store(unsigned *p, unsigned a) { return (*p = ~a); }
static void __attribute__((noinline)) inv_dead(unsigned *p) { *p = ~*p; }
static unsigned __attribute__((noinline)) inv_load(unsigned *p) { return ~*p; }
static unsigned __attribute__((noinline)) inv_reg(unsigned a) { return ~a; }
static int __attribute__((noinline)) neg(int *p) { return (*p = -*p); }
static int __attribute__((noinline)) mag(int *p) { return (*p = __builtin_abs(*p)); }
static int __attribute__((noinline)) neg_load(int *p) { return -*p; }
static int __attribute__((noinline)) mag_load(int *p) { return __builtin_abs(*p); }
static int __attribute__((noinline)) neg_reg(int a) { return -a; }
static int __attribute__((noinline)) mag_reg(int a) { return __builtin_abs(a); }
static void __attribute__((noinline)) neg_store(int *p, int a) { *p = -a; }
static void __attribute__((noinline)) mag_store(int *p, int a) { *p = __builtin_abs(a); }
static float __attribute__((noinline)) negf(float *p) { return (*p = -*p); }
static float __attribute__((noinline)) magf(float *p) { return (*p = __builtin_fabsf(*p)); }
static float __attribute__((noinline)) negf_load(float *p) { return -*p; }
static float __attribute__((noinline)) magf_reg(float a) { return __builtin_fabsf(a); }

#define CHECK(n, cond) do { if (!(cond)) { fail_id = (n); return 1; } } while (0)
int main(void)
{
    unsigned x = u[1];
    CHECK(1, inv(u+1) == ~x && u[1] == ~x);
    CHECK(2, inv_store(u+1, 0123U) == ~0123U && u[1] == ~0123U);
    inv_dead(u+1);
    CHECK(3, u[1] == 0123U && inv_load(u+1) == ~0123U && inv_reg(0U) == ~0U);
    CHECK(4, neg(s+1) == 37 && s[1] == 37);
    CHECK(5, neg(s+1) == -37 && mag(s+1) == 37 && s[1] == 37);
    CHECK(6, neg_load(s+1) == -37 && mag_load(s+1) == 37);
    CHECK(7, neg_reg(0) == 0 && mag_reg(-34359738367) == 34359738367);
    neg_store(s+1, 123); CHECK(8, s[1] == -123);
    mag_store(s+1, -456); CHECK(9, s[1] == 456);
    CHECK(10, negf(f+1) == 2.5f && f[1] == 2.5f);
    CHECK(11, negf(f+1) == -2.5f && magf(f+1) == 2.5f && f[1] == 2.5f);
    CHECK(12, negf_load(f+1) == -2.5f && magf_reg(-3.5f) == 3.5f);
    CHECK(13, u[0] == 0123456U && u[2] == 0654321U && s[0] == 19 && s[2] == 61);
    CHECK(14, f[0] == 1.0f && f[2] == 4.0f);
    fail_id = 0;
    return 0;
}
