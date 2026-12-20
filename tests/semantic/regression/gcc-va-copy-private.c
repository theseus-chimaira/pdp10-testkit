/* All members of a private cursor copy group must have stack provenance.
   Reinitialization after va_end creates a copy cycle in the use graph. */
#include <varargs.h>
#define NI __attribute__((noinline))
volatile unsigned fail_id;

int NI copy_private(int n, ...)
{
    va_list a, b, c;
    int x, y, z, w;
    __builtin_stdarg_start(a, n);
    x = va_arg(a, int);
    __va_copy(b, a);
    __va_copy(c, b);
    y = va_arg(b, int);
    z = va_arg(c, int);
    va_end(a);
    __va_copy(a, b);
    w = va_arg(a, int);
    va_end(a);
    va_end(b);
    va_end(c);
    return x + 2*y + 3*z + 4*w;
}

/* Even a direct local copy can receive a tagged cursor through another
   member.  The proof must not accept only the apparently private list. */
static int NI copy_mixed(va_list incoming, int n, ...)
{
    va_list a, b, c;
    int x;
    __builtin_stdarg_start(a, n);
    __va_copy(b, a);
    x = va_arg(b, int);
    va_end(b);
    __va_copy(b, incoming);
    __va_copy(c, b);
    if (x != 7 || va_arg(c, int) != 11 || va_arg(c, int) != 13)
        return 1;
    va_end(c);
    va_end(b);
    va_end(a);
    return 0;
}

static int NI legacy_source(va_alist) va_dcl
{
    va_list a;
    int r;
    va_start(a);
    r = copy_mixed(a, 0, 7);
    if (va_arg(a, int) != 11 || va_arg(a, int) != 13)
        return 2;
    va_end(a);
    return r;
}

int main(void)
{
    fail_id = 1;
    if (copy_private(0, 1, 2, 3) != 23) return 1;
    fail_id = 2;
    if (legacy_source(11, 13)) return 1;
    fail_id = 0;
    return 0;
}
