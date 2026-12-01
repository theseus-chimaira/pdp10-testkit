/* First defined failing arithmetic-rand.c case, isolated from the
 * random generator and any later overflow cases. Independently:
 * 1023 / -16384 = 0, remainder 1023, and 1023 < 16384.
 * Keep the original promoted magnitude comparison. */
/* All values fit signed short; quotient and remainder are exact. */
#define ABS(x) ((x) >= 0 ? (x) : -(x))
volatile signed short x = 1023, y = -16384;
volatile unsigned int fail_id;
__attribute__((noinline)) static int check(signed short xx, signed short yy)
{
    signed short q, r;
    q = xx / yy;
    r = xx % yy;
    if (q != 0 || r != 1023) return 1;
    if (ABS(r) >= (unsigned short) ABS(yy)) return 2;
    if ((signed short)(q * yy + r) != xx) return 3;
    return 0;
}
int main(void)
{
    fail_id = check(x, y);
    return fail_id;
}
