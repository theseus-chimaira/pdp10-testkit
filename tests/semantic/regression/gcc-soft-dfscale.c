/* Compare exact constant scaling with the general software arithmetic.
   Include both signs, low fraction bits, zero fractions, and exponent
   wrap.  Runtime factors prevent the reference calls from folding. */
extern void abort(void);
volatile unsigned fail_id;
static volatile double value, factor;
union df_value { double d; unsigned long w[2]; };

static void match(double a, double b)
{
    union df_value x, y;
    x.d = a;
    y.d = b;
    if (x.w[0] != y.w[0] || x.w[1] != y.w[1])
        abort();
}

static void check(unsigned long hi, unsigned long lo)
{
    union df_value u;
    u.w[0] = hi;
    u.w[1] = lo;
    value = u.d;
    factor = 2.0;
    match(value / 2.0, value / factor);
    match(value * 2.0, value * factor);
    factor = 0.125;
    match(value / 0.125, value / factor);
    match(value * 0.125, value * factor);
}

int main(void)
{
    fail_id = 1; check(0, 0);
    fail_id = 2; check(0201400000000UL, 1UL);
    fail_id = 3; check(0576400000000UL, 0777777777777UL);
    fail_id = 4; check(0200000000000UL, 0);
    fail_id = 5; check(0201000000000UL, 1UL);
    fail_id = 6; check(0377400000000UL, 0377777777777UL);
    fail_id = 7; check(0000400000000UL, 0);
    fail_id = 8; check(0576377777777UL, 0400000000000UL);
    fail_id = 0;
    return 0;
}
