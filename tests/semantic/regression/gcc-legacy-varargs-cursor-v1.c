/* Native PDP-10 legacy va_list: register pairs are in ascending
   word order while the stack grows down by arguments.  Exercise
   every register boundary, immutable register homes, and reuse of
   the same cursor by an ordinary (non-variadic) consumer. */
#include <varargs.h>

typedef unsigned long W;
typedef unsigned long long U;
#define NI __attribute__((noinline))
#define WIDE 0x123456789abcdefULL
#define TAIL 0123456701234UL

struct three { W a, b, c; };
static struct three data = { 11, 22, 33 };
static volatile int n_v1;
volatile unsigned fail_id;

/* By-value cursor traversal must not consume the caller's copy. */
static W NI scalar_copy(va_list ap)
{
    W a = va_arg(ap, W);
    return a;
}

static U NI wide_copy(va_list ap)
{
    U a = va_arg(ap, U);
    return a;
}

static double NI double_copy(va_list ap)
{
    double a = va_arg(ap, double);
    return a;
}

static int NI skip_and_read(va_list *ap, int count)
{
    int i;
    for (i = 0; i < count; ++i) {
        if (va_arg(*ap, int) != i+1)
            return 0;
    }
    return 1;
}

static int NI check(va_alist)
    va_dcl
{
    va_list ap, cp;
    int count = n_v1;

    va_start(ap);
    if (!skip_and_read(&ap, count))
        return 1;
    __va_copy(cp, ap);
    if (wide_copy(ap) != WIDE || va_arg(ap, U) != WIDE)
        return 2;
    if (va_arg(cp, U) != WIDE)
        return 3;
    if (scalar_copy(ap) != TAIL || va_arg(ap, W) != TAIL)
        return 4;
    if (va_arg(cp, W) != TAIL)
        return 5;
    va_end(cp);
    va_end(ap);

    /* Starting again must not observe a mutated register save area. */
    va_start(ap);
    if (!skip_and_read(&ap, count) ||
        va_arg(ap, U) != WIDE || va_arg(ap, W) != TAIL)
        return 6;
    va_end(ap);
    return 0;
}

static int NI check_double(va_alist)
    va_dcl
{
    va_list ap, cp;
    int count = n_v1;

    va_start(ap);
    if (!skip_and_read(&ap, count))
        return 1;
    __va_copy(cp, ap);
    /* Unlike an integer double, this value has nonzero low word. */
    if (double_copy(ap) != 1.23456789012345 ||
        va_arg(ap, double) != 1.23456789012345)
        return 2;
    if (va_arg(cp, double) != 1.23456789012345 ||
        va_arg(cp, W) != TAIL || va_arg(ap, W) != TAIL)
        return 3;
    va_end(cp);
    va_end(ap);
    return 0;
}

/* Three-word aggregate is BLKmode: it consumes three logical
   register slots but actually resides on the stack. */
static int NI named_aggregate(s, va_alist)
    struct three s;
    va_dcl
{
    va_list ap;
    if (s.a != 11 || s.b != 22 || s.c != 33)
        return 1;
    va_start(ap);
    if (va_arg(ap, U) != WIDE || va_arg(ap, W) != TAIL)
        return 2;
    va_end(ap);
    return 0;
}

static int NI unnamed_aggregate(va_alist)
    va_dcl
{
    va_list ap, cp;
    struct three s;
    va_start(ap);
    __va_copy(cp, ap);
    s = va_arg(ap, struct three);
    if (s.a != 11 || s.b != 22 || s.c != 33)
        return 1;
    if (va_arg(ap, U) != WIDE || va_arg(ap, W) != TAIL)
        return 2;
    s = va_arg(cp, struct three);
    if (s.a != 11 || s.b != 22 || s.c != 33 ||
        va_arg(cp, U) != WIDE || va_arg(cp, W) != TAIL)
        return 3;
    va_end(cp);
    va_end(ap);
    return 0;
}

static int NI named_split(a, b, c, u, va_alist)
    int a, b, c;
    U u;
    va_dcl
{
    va_list ap;
    if (a != 1 || b != 2 || c != 3 || u != WIDE)
        return 1;
    va_start(ap);
    if (va_arg(ap, W) != TAIL || va_arg(ap, U) != WIDE)
        return 2;
    va_end(ap);
    return 0;
}

int main(void)
{
    fail_id = 1;
    n_v1 = 0;
    if (check(WIDE, TAIL) || check_double(1.23456789012345, TAIL))
        return 1;
    fail_id = 2;
    n_v1 = 1;
    if (check(1,WIDE,TAIL) || check_double(1,1.23456789012345,TAIL))
        return 2;
    fail_id = 3;
    n_v1 = 2;
    if (check(1,2,WIDE,TAIL) || check_double(1,2,1.23456789012345,TAIL))
        return 3;
    fail_id = 4;
    n_v1 = 3;
    if (check(1,2,3,WIDE,TAIL) || check_double(1,2,3,1.23456789012345,TAIL))
        return 4;
    fail_id = 5;
    n_v1 = 4;
    if (check(1,2,3,4,WIDE,TAIL) ||
        check_double(1,2,3,4,1.23456789012345,TAIL))
        return 5;
    fail_id = 6;
    if (named_aggregate(data, WIDE, TAIL))
        return 6;
    fail_id = 7;
    if (unnamed_aggregate(data, WIDE, TAIL))
        return 7;
    fail_id = 8;
    if (named_split(1,2,3,WIDE,TAIL,WIDE))
        return 8;
    fail_id = 0;
    return 0;
}
