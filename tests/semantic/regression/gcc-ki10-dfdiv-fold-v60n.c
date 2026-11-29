/* Compare constant and hardware double division bit for bit.  KI10 DFDV
 * discards the remainder; later machines round.  Exact values and signs
 * must retain their significant bits. Hardware DFDV may clear the
 * ignored sign bit of the low word; do not compare that bit. */
extern void abort(void);
volatile unsigned fail_id;
static volatile double dividend, divisor;
union df_word_v60n { double d; unsigned long w[2]; };
static void check_v60n(double expected, double a, double b)
    __attribute__((noinline));
static void check_v60n(double expected, double a, double b)
{
    union df_word_v60n folded, runtime;
    dividend = a;
    divisor = b;
    folded.d = expected;
    runtime.d = dividend / divisor;
    if (folded.w[0] != runtime.w[0] || ((folded.w[1] ^ runtime.w[1]) & 0377777777777UL) != 0)
        abort();
}
#define CHECK(n,a,b) do { fail_id = n; check_v60n((a)/(b),a,b); } while (0)
int main(void)
{
    CHECK(1, 3570.0, 45.0);
    CHECK(2, 1.0, 3.0);
    CHECK(3, 2.0, 3.0);
    CHECK(4, 5.0, 7.0);
    CHECK(5, 7.0, 5.0);
    CHECK(6, -3570.0, 45.0);
    CHECK(7, 1.0, -3.0);
    CHECK(8, -5.0, -7.0);
    CHECK(9, -8.0, 2.0);
    CHECK(10, 0.0, 3.0);
    CHECK(11, 0.125, 0.25);
    CHECK(12, 8.0, 8.0);
    fail_id = 0;
    return 0;
}
