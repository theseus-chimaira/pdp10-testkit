/* GNU C: a nested callee uses the enclosing saved VLA bound.
 * Check actual by-value argument contents and a following scalar. */
volatile unsigned fail_id;
int main(void)
{
    volatile int n = 3;
    struct record { int a[n]; } value;
    int check(struct record arg, int sentinel)
    {
        if (arg.a[0] != 11) return 1;
        if (arg.a[1] != 22) return 2;
        if (arg.a[2] != 33) return 3;
        if (sentinel != 77) return 4;
        arg.a[1] = 99;
        return 0;
    }
    value.a[0] = 11;
    value.a[1] = 22;
    value.a[2] = 33;
    fail_id = check(value, 77);
    if (!fail_id && value.a[1] != 22) fail_id = 5;
    return fail_id != 0;
}
