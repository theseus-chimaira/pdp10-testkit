/* An ordinary assembly caller of a nested callback must see the same
 * callee-preserved AC14 as for any other C function.  Also verify real
 * stack arguments, direct nested calls and independent activations. */
extern void abort(void);
volatile unsigned fail_id;
typedef long (*callback_v60r)(long, long, long, long, long, long, long);
extern long invoke_preserved_v60r(callback_v60r);

static void outer_v60r(long seed) __attribute__((noinline));
static void outer_v60r(long seed)
{
    volatile long captured = seed;

    long __attribute__((noinline)) add_v60r(long n)
    {
        return captured + n;
    }

    long __attribute__((noinline)) callback(long a, long b, long c,
                                           long d, long e, long f, long g)
    {
        long value;
        if (a != 1 || b != 2 || c != 3 || d != 4 ||
            e != 5 || f != 6 || g != 7)
            abort();
        value = add_v60r(a+b+c+d+e+f+g);
        ++captured;
        return value;
    }

    long __attribute__((noinline)) plain(long a, long b, long c,
                                        long d, long e, long f, long g)
    {
        return a+b+c+d+e+f+g;
    }

    if (callback(1,2,3,4,5,6,7) != seed+28) abort();
    if (captured != seed+1) abort();
    if (invoke_preserved_v60r(callback) != seed+29) abort();
    if (captured != seed+2) abort();
    if (add_v60r(10) != seed+12) abort();
    if (invoke_preserved_v60r(plain) != 28) abort();
}

int main(void)
{
    fail_id = 1;
    outer_v60r(20);
    fail_id = 2;
    outer_v60r(100);
    fail_id = 0;
    return 0;
}
