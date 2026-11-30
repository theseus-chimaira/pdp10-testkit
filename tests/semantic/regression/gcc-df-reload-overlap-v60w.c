/* Independent scalar DF register-pair transport and reload pressure.
 * Raw word checks avoid depending on DF comparison to check transport. */
typedef unsigned long W;
typedef union { double d; W w[2]; } DF;
#define NOINLINE __attribute__((noinline))
volatile unsigned fail_id;
static volatile DF left, right, observed, result;
static volatile unsigned tag;

static double NOINLINE sink(unsigned t, double a, unsigned u)
{
    tag = t + u;
    return a;
}

static double NOINLINE forward_up(double a)
{
    return sink(1, a, 2);
}

static double NOINLINE forward_down(double a, double b)
{
    observed.d = a;
    return sink(2, b, 3);
}

static double NOINLINE select_value(double a, double b, double c, double d)
{
    /* Keep multiple DF pairs live across repeated constant reloads. */
    double x = a + b;
    double y = c + d;
    observed.d = y;
    if (a != 1.5 || c != 1.5) return 100.0;
    if (b != -2.0 || d != 2.0) return 101.0;
    if (x != -0.5 || y != 3.5) return 102.0;
    return x;
}

int main(void)
{
    left.w[0] = 0201400000000UL;
    left.w[1] = 0123456701234UL;
    right.w[0] = 0575400000000UL;
    right.w[1] = 0654321076543UL;
    fail_id = 1;
    result.d = forward_up(left.d);
    if (result.w[0] != left.w[0] || result.w[1] != left.w[1] || tag != 3)
        return 1;
    fail_id = 2;
    result.d = forward_down(left.d, right.d);
    if (result.w[0] != right.w[0] || result.w[1] != right.w[1]
        || observed.w[0] != left.w[0] || observed.w[1] != left.w[1]
        || tag != 5) return 2;
    left.d = 1.5;
    right.d = -2.0;
    fail_id = 3;
    result.d = select_value(left.d, right.d, left.d, 2.0);
    /* Hardware DF arithmetic can clear the redundant continuation sign.
     * Compare every significant bit; the transport checks above compare
     * both complete physical words without masking. */
    if (result.w[0] != 0577400000000UL || (result.w[1] & 0377777777777UL) != 0)
        return 3;
    fail_id = 0;
    return 0;
}
