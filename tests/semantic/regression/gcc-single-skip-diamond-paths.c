/* Both outcomes of one-word call and arithmetic arms, and a multiword
   control case that must not be treated as a single PDP-6 skip slot. */
#define NI __attribute__((noinline))
volatile unsigned calls;
static int NI observe(void)
{
    ++calls;
    return 7;
}
static int NI guarded_call(int x)
{
    int y = 33;
    if (x < 7) y = observe();
    return x + y;
}
static int NI guarded_arithmetic(int x, int y)
{
    int r = 0;
    if (x < 0) r += 100;
    if (x == y) r += 20;
    return r + x;
}
static int NI guarded_multiple(int x)
{
    int y = 33;
    if (x < 7) {
        y = observe();
        ++calls;
    }
    return x + y;
}
int main(void)
{
    calls = 0;
    if (guarded_call(6) != 13 || calls != 1) return 1;
    if (guarded_call(7) != 40 || calls != 1) return 2;
    if (guarded_arithmetic(-3, -3) != 117) return 3;
    if (guarded_arithmetic(-3, 5) != 97) return 4;
    if (guarded_arithmetic(5, 5) != 25) return 5;
    if (guarded_arithmetic(5, -3) != 5) return 6;
    if (guarded_multiple(6) != 13 || calls != 3) return 7;
    if (guarded_multiple(7) != 40 || calls != 3) return 8;
    return 0;
}
