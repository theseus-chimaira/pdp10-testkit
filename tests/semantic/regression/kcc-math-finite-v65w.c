/* Exact floor and finite pow tests, independent of constant folding.
 * Fractional power reference values computed at 85 decimal digits. */
#include <math.h>
#include <errno.h>

volatile int fail_id;
static double (*volatile call_floor)(double) = floor;
static double (*volatile call_pow)(double, double) = pow;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return 1; } while (0)

static int close_relative(double value, double expected)
{
    double ratio = value / expected;

    return ratio >= 1.0 - 0x1p-51 && ratio <= 1.0 + 0x1p-51;
}

static const double floor_cases[][2] = {
    {0.0, 0.0}, {0.1, 0.0}, {-0.1, -1.0}, {0.999, 0.0},
    {1.5, 1.0}, {-1.5, -2.0}, {2.0, 2.0}, {-2.0, -2.0},
    {0x1.00001p26, 67108928.0}, {-0x1.00001p26, -67108928.0},
    {67108864.25, 67108864.0}, {-67108864.25, -67108865.0},
    {34359738368.5, 34359738368.0}, {-34359738368.5, -34359738369.0},
    {0x1.0000000000000008p60, 0x1p60},
    {-0x1.0000000000000008p60, -(0x1p60 + 1.0)},
    {DBL_MIN, 0.0}, {-DBL_MIN, -1.0}, {DBL_MAX, DBL_MAX}, {-DBL_MAX, -DBL_MAX}
};

static const double power_cases[][3] = {
    {2.0, 10.0, 1024.0}, {2.0, -10.0, 0.0009765625},
    {-2.0, 3.0, -8.0}, {-2.0, -3.0, -0.125}, {-2.0, 4.0, 16.0},
    {1.5, 3.0, 3.375}, {0.5, -4.0, 16.0}, {2.0, 126.0, 0x1p126},
    {2.0, -129.0, DBL_MIN}, {-2.0, -129.0, -DBL_MIN},
    {-1.0, 2305843009213693953.0, -1.0}, {-1.0, 0x1p62, 1.0},
    {-1.0, -2305843009213693953.0, -1.0}, {1.0, DBL_MAX, 1.0},
    {0.0, 0.0, 1.0}, {0.0, 0.5, 0.0}, {3.0, DBL_MIN, 1.0}
};

static const double fractional_cases[][3] = {
    {2.0, 0.5, 1.414213562373095048801689},
    {0.5, 0.5, 0.7071067811865475244008444},
    {3.0, -0.25, 0.7598356856515925473311878},
    {1.25, 17.5, 49.65068306494545994154541},
    {1.5, 100.25, 449933904430295260.2639169},
    {0.875, 500.125, 9.926074210197415606238880e-30},
    {9.0, 0.5, 3.0}, {81.0, 0.25, 3.0},
    {0.125, -2.5, 181.0193359837561662466162},
    {1.0 - 0x1p-40, 0x1p40, 0.3678794411712750293942054},
    {1.0 + 0x1p-40, 0x1p40, 2.718281828457809103899834},
    {1.0 - 0x1p-61, 0x1p61, 0.3678794411714423215157526},
    {1.0 + 0x1p-61, 0x1p61, 2.718281828459045234770854}
};

int main(void)
{
    unsigned int i;
    double result;
    union { double d; unsigned long w[2]; } bits;

    union { float f; unsigned long w; } fbits;
    union { long double d; unsigned long w[2]; } lbits;

    fbits.f = FLT_MIN;
    CHECK(3, fbits.w == 000400000000UL);
    fbits.f = FLT_MAX;
    CHECK(4, fbits.w == 0377777777777UL);
    fbits.f = FLT_EPSILON;
    CHECK(5, fbits.w == 0147400000000UL);
    lbits.d = LDBL_MIN;
    CHECK(6, lbits.w[0] == 000400000000UL && lbits.w[1] == 0);
    lbits.d = LDBL_MAX;
    CHECK(7, lbits.w[0] == 0377777777777UL &&
             lbits.w[1] == 0377777777777UL);
    bits.d = DBL_EPSILON;
    CHECK(8, bits.w[0] == 0104400000000UL && bits.w[1] == 0);
    errno = 17;
    bits.d = DBL_MIN;
    CHECK(1, bits.w[0] == 000400000000UL && bits.w[1] == 0);
    bits.d = DBL_MAX;
    CHECK(2, bits.w[0] == 0377777777777UL && bits.w[1] == 0377777777777UL);
    for (i = 0; i < sizeof floor_cases / sizeof floor_cases[0]; ++i)
        CHECK(100+i, call_floor(floor_cases[i][0]) == floor_cases[i][1] && errno == 17);
    for (i = 0; i < sizeof power_cases / sizeof power_cases[0]; ++i)
        CHECK(200+i, call_pow(power_cases[i][0], power_cases[i][1]) == power_cases[i][2] && errno == 17);
    for (i = 0; i < sizeof fractional_cases / sizeof fractional_cases[0]; ++i) {
        result = call_pow(fractional_cases[i][0], fractional_cases[i][1]);
        CHECK(300+i, close_relative(result, fractional_cases[i][2]) && errno == 17);
    }
    errno = 0;
    CHECK(400, call_pow(-2.0, 0.5) == 0.0 && errno == EDOM);
    errno = 0;
    CHECK(401, call_pow(0.0, -1.0) == HUGE_VAL && errno == ERANGE);
    errno = 0;
    CHECK(402, call_pow(2.0, 127.0) == HUGE_VAL && errno == ERANGE);
    errno = 0;
    CHECK(403, call_pow(-2.0, 127.0) == -HUGE_VAL && errno == ERANGE);
    errno = 0;
    CHECK(404, call_pow(2.0, -130.0) == 0.0 && errno == ERANGE);
    errno = 0;
    CHECK(405, call_pow(2.0, DBL_MAX) == HUGE_VAL && errno == ERANGE);
    errno = 0;
    CHECK(406, call_pow(2.0, -DBL_MAX) == 0.0 && errno == ERANGE);
    errno = 0;
    CHECK(407, call_pow(0.5, DBL_MAX) == 0.0 && errno == ERANGE);
    errno = 0;
    CHECK(408, call_pow(0.5, -DBL_MAX) == HUGE_VAL && errno == ERANGE);
    fail_id = 0;
    return 0;
}
