/* A 36-bit ADD operand must not be classified by its low 32 bits.
 * Each operation stores to memory and also returns the stored value.
 * The real +/-1 and zero cases must remain correct. */
typedef unsigned long W;
static W x;
static W plus1(void) { return x += 0040000000001UL; }
static W plus0(void) { return x += 0040000000000UL; }
static W plusm1(void) { return x += 0037777777777UL; }
static W minus1(void) { return x -= 0040000000001UL; }
static W minus0(void) { return x -= 0040000000000UL; }
static W minusm1(void) { return x -= 0037777777777UL; }
static W inc(void) { return x += 1; }
static W dec(void) { return x -= 1; }
static W same(void) { return x += 0; }
static int check(W (*f)(void), W expect)
{
    W got;
    x = 012345UL;
    got = f();
    return got == expect && x == expect;
}
int main(void)
{
    if (!check(plus1, 0040000012346UL)) return 1;
    if (!check(plus0, 0040000012345UL)) return 2;
    if (!check(plusm1, 0040000012344UL)) return 3;
    if (!check(minus1, 0740000012344UL)) return 4;
    if (!check(minus0, 0740000012345UL)) return 5;
    if (!check(minusm1, 0740000012346UL)) return 6;
    if (!check(inc,012346UL)) return 7;
    if (!check(dec,012344UL)) return 8;
    if (!check(same,012345UL)) return 9;
    return 0;
}
