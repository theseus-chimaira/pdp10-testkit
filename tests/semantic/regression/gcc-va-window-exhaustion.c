/* A fixed stack aggregate at least as large as the legacy argument
   register window always leaves an untagged stack cursor.  Exercise
   every initial phase, including an already exhausted cursor. */
#include <varargs.h>
#define NI __attribute__((noinline))

typedef unsigned long W;
typedef unsigned long long U;
struct four { W a, b, c, d; };
struct five { W a, b, c, d, e; };

static struct four q = { 11, 12, 13, 14 };
static struct five p = { 21, 22, 23, 24, 25 };
static volatile int count;
volatile unsigned fail_id;

int NI take_four(va_list *ap)
{
    struct four x = va_arg(*ap, struct four);
    return x.a == 11 && x.b == 12 && x.c == 13 && x.d == 14;
}

int NI take_five(va_list *ap)
{
    struct five x = va_arg(*ap, struct five);
    return x.a == 21 && x.b == 22 && x.c == 23 && x.d == 24 && x.e == 25;
}

static int NI check(va_alist)
    va_dcl
{
    va_list ap, cp;
    int i;
    va_start(ap);
    for (i = 0; i < count; ++i)
        if (va_arg(ap, int) != i+1)
            return 1;
    __va_copy(cp, ap);
    if (!take_four(&ap) || !take_five(&ap))
        return 2;
    if (va_arg(ap, U) != 0x123456789abcdefULL || va_arg(ap, W) != 31)
        return 3;
    if (!take_four(&cp) || !take_five(&cp))
        return 4;
    if (va_arg(cp, U) != 0x123456789abcdefULL || va_arg(cp, W) != 31)
        return 5;
    va_end(cp);
    va_end(ap);
    return 0;
}

static int NI check_five_first(va_alist)
    va_dcl
{
    va_list ap;
    int i;
    va_start(ap);
    for (i = 0; i < count; ++i)
        if (va_arg(ap, int) != i+1)
            return 1;
    if (!take_five(&ap) || va_arg(ap, W) != 31)
        return 2;
    va_end(ap);
    return 0;
}

int main(void)
{
    count = 0; fail_id = 1;
    if (check(q,p,0x123456789abcdefULL,31UL) || check_five_first(p,31UL))
        return 1;
    count = 1; fail_id = 2;
    if (check(1,q,p,0x123456789abcdefULL,31UL) || check_five_first(1,p,31UL))
        return 2;
    count = 2; fail_id = 3;
    if (check(1,2,q,p,0x123456789abcdefULL,31UL) || check_five_first(1,2,p,31UL))
        return 3;
    count = 3; fail_id = 4;
    if (check(1,2,3,q,p,0x123456789abcdefULL,31UL) || check_five_first(1,2,3,p,31UL))
        return 4;
    count = 4; fail_id = 5;
    if (check(1,2,3,4,q,p,0x123456789abcdefULL,31UL)
        || check_five_first(1,2,3,4,p,31UL))
        return 5;
    fail_id = 0;
    return 0;
}
