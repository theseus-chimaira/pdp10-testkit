/* A prototyped variadic function can also receive a legacy va_list.
   Merely being an ANSI variadic callee is not proof that all of its
   local cursors are stack-only.  Exercise assignments, address escape,
   va_copy, normal ANSI initialization and an indirect unprototyped
   call. */
#include <varargs.h>

typedef unsigned long W;
typedef unsigned long long U;
#define NI __attribute__((noinline))
#define WIDE 0x123456789abcdefULL
#define TAIL 0123456701234UL
volatile unsigned fail_id;
static volatile int selector_v1;

static void NI replace(va_list *dst, va_list src)
{
    *dst = src;
}

static int NI receive(va_list incoming, int mode, ...)
{
    va_list ap;
    __builtin_stdarg_start(ap, mode);
    if (__builtin_va_arg(ap, int) != 17)
        return 1;
    if (mode == 1)
        ap = incoming;
    else if (mode == 2)
        replace(&ap, incoming);
    else if (mode == 3)
        __builtin_va_copy(ap, incoming);
    if (__builtin_va_arg(ap, U) != WIDE)
        return 2;
    if (__builtin_va_arg(ap, W) != TAIL)
        return 3;
    __builtin_va_end(ap);
    return 0;
}

/* This cursor is provably private and is initialized only by the
   ANSI start operation.  It should use the direct stack lowering. */
static int NI plain(int n, ...)
{
    va_list ap;
    int i, sum = 0;
    __builtin_stdarg_start(ap, n);
    for (i = 0; i < n; ++i)
        sum += __builtin_va_arg(ap, int);
    __builtin_va_end(ap);
    return sum;
}

static int NI source(va_alist)
    va_dcl
{
    va_list ap, cp;
    int m;
    va_start(ap);
    for (m = 0; m < 4; ++m) {
        selector_v1 = m;
        __va_copy(cp, ap);
        if (receive(cp, selector_v1, 17, WIDE, TAIL))
            return m+1;
        if (va_arg(cp, U) != WIDE || va_arg(cp, W) != TAIL)
            return m+5;
        va_end(cp);
    }
    if (va_arg(ap, U) != WIDE || va_arg(ap, W) != TAIL)
        return 9;
    va_end(ap);
    return 0;
}

static void NI __attribute__((noreturn))
finish(dummy, va_alist)
    int dummy;
    va_dcl
{
    va_list ap;
    va_start(ap);
    if (dummy != 17 || va_arg(ap, U) != WIDE ||
        va_arg(ap, W) != TAIL || va_arg(ap, int) != 42) {
        fail_id = 4;
        exit(1);
    }
    va_end(ap);
    fail_id = 0;
    exit(0);
}

int main(void)
{
    int (*volatile fn)() = source;
    fail_id = 1;
    if (sizeof(va_list) != sizeof(int *))
        return 1;
    fail_id = 2;
    if (fn(WIDE, TAIL))
        return 2;
    fail_id = 3;
    if (plain(selector_v1, 3, 5, 7) != 15)
        return 3;
    finish(17, WIDE, TAIL, 42);
}
