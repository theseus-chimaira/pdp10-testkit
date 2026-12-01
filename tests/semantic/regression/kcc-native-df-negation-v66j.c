/* Native KI10/KS10 D-format: bit 0 of the continuation word is padding.
 * DEC processor reference (June 1982), sections 1.4 and 2.2: native
 * floating operations clear it; operands ignore it. Test all 71 value
 * bits, preserving the software-format sign-copy oracle separately. */
typedef unsigned long word;
typedef union { double d; word w[2]; } df;
static volatile df x, y;
#define LOW_MASK 0377777777777UL
static int check(word hi, word lo)
{
    return y.w[0] == hi && (y.w[1] & LOW_MASK) == lo;
}
int main(void)
{
    x.w[0] = 0201400000000UL; x.w[1] = 0;
    y.d = -x.d;
    if (!check(0576400000000UL, 0) || y.d != -1.0) return 1;
    x.d = y.d; y.d = -x.d;
    if (!check(0201400000000UL, 0) || y.d != 1.0) return 2;
    /* A nonzero least-significant fraction bit requires a borrow. */
    x.w[0] = 0201400000000UL; x.w[1] = 1;
    y.d = -x.d;
    if (!check(0576377777777UL, LOW_MASK)) return 3;
    x.d = y.d; y.d = -x.d;
    if (!check(0201400000000UL, 1)) return 4;
    /* Both valid operand padding encodings must negate identically. */
    x.w[0] = 0576377777777UL; x.w[1] = LOW_MASK;
    y.d = -x.d;
    if (!check(0201400000000UL, 1)) return 5;
    x.w[1] = 0777777777777UL;
    y.d = -x.d;
    if (!check(0201400000000UL, 1)) return 6;
    x.d = 0.0; y.d = -x.d;
    if (!check(0, 0)) return 7;
    y.d = -0.25;
    if (!check(0600400000000UL, 0) || y.d != -0.25) return 8;
    return 0;
}
