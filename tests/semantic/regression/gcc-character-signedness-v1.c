/* The GCC target has unsigned plain char (9 bits) and unsigned SIXBIT
 * char6. Explicit signed types must retain signed loads and promotions.
 * Volatile objects prevent constant folding from replacing the loads. */
#include "insns.h"

volatile int fail_id;
static volatile char plain;
static volatile signed char signed9;
static volatile unsigned char unsigned9;
static volatile char6 sixbit;
static volatile int6 signed6;
static volatile uchar6 unsigned6;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return 1; } while (0)

int main(void)
{
    plain = (char)-49;
    signed9 = -49;
    unsigned9 = (unsigned char)-49;
    sixbit = (char6)-31;
    signed6 = -31;
    unsigned6 = (uchar6)-31;
    CHECK(1, (int)plain == 463);
    CHECK(2, (int)signed9 == -49);
    CHECK(3, (int)unsigned9 == 463);
    CHECK(4, (int)sixbit == 33);
    CHECK(5, (int)signed6 == -31);
    CHECK(6, (int)unsigned6 == 33);
    plain = (char)-1;
    signed9 = -0400;
    sixbit = (char6)-1;
    signed6 = -040;
    CHECK(7, (int)plain == 0777);
    CHECK(8, (int)signed9 == -0400);
    CHECK(9, (int)sixbit == 077);
    CHECK(10, (int)signed6 == -040);
    fail_id = 0;
    return 0;
}
