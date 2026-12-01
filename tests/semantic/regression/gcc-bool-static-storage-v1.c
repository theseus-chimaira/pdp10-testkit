/* Standalone _Bool occupies the rightmost 9-bit byte of its word.
 * Array elements retain the left-to-right packed representation.
 * Volatile accesses must read actual initialized storage. */
volatile _Bool b_zero = 0;
volatile _Bool b_positive = 2;
volatile _Bool b_negative = -512;
volatile const _Bool b_real = 0.125;
static int target;
volatile _Bool b_pointer = &target;
volatile _Bool b_array[5] = { 2, 0, -3, 0, 7 };
volatile signed char s_char = -2;
volatile unsigned char u_char = 0401;
volatile short s_short = -17;
volatile unsigned short u_short = 0200001;
volatile int fail_id;

static _Bool *volatile static_pointer;

/* A byte-pointer read must agree with the direct scalar read. */
static int check_indirect(volatile _Bool *p)
{
    return *p == 1;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    static _Bool local_static = 4;

    CHECK(1, !b_zero && b_positive == 1 && b_negative == 1);
    CHECK(2, b_real == 1 && b_pointer == 1);
    CHECK(3, check_indirect(&b_positive) && check_indirect(&b_negative));
    static_pointer = &local_static;
    CHECK(4, *static_pointer == 1);
    CHECK(5, b_array[0] == 1 && b_array[1] == 0 && b_array[2] == 1 &&
             b_array[3] == 0 && b_array[4] == 1);
    CHECK(6, s_char == -2 && u_char == 0401 && s_short == -17 &&
             u_short == 0200001);
    b_positive = 0;
    CHECK(7, !b_positive && b_negative == 1);
    b_positive = 8;
    CHECK(8, b_positive == 1 && b_negative == 1);
    fail_id = 0;
    return 0;
}
