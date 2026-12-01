/* GNU variable-sized aggregate extension: mixed dynamic and fixed
   stack slots, repeated calls, independent va_list copies. */
#include <stdarg.h>
typedef unsigned long W;
#define NI __attribute__((noinline))
static volatile int n_v1;
volatile unsigned fail_id;

static int NI receive(int n, ...)
{
    struct { char a[n]; } x, y;
    va_list ap, cp;
    int i;
    va_start(ap, n);
    if (va_arg(ap, W) != 0123456701234UL)
        return 1;
    __va_copy(cp, ap);
    x = va_arg(ap, __typeof__(x));
    if (va_arg(ap, W) != 0765432101234UL)
        return 2;
    y = va_arg(ap, __typeof__(y));
    if (va_arg(ap, W) != 0777777777777UL)
        return 3;
    for (i = 0; i < n; ++i)
        if ((unsigned)x.a[i] != (unsigned)(i+257) ||
            (unsigned)y.a[i] != (unsigned)(511-i))
            return 4;
    y = va_arg(cp, __typeof__(y));
    for (i = 0; i < n; ++i)
        if (y.a[i] != x.a[i])
            return 5;
    va_end(cp);
    va_end(ap);
    return 0;
}

static int NI send(int n)
{
    struct { char a[n]; } x, y;
    int i, j;
    for (i = 0; i < n; ++i) {
        x.a[i] = i+257;
        y.a[i] = 511-i;
    }
    for (j = 0; j < 3; ++j) {
        i = receive(n, 0123456701234UL, x, 0765432101234UL,
                    y, 0777777777777UL);
        if (i)
            return i;
    }
    return 0;
}

int main(void)
{
    int i, r;
    for (i = 1; i <= 17; ++i) {
        n_v1 = i;
        fail_id = i*010;
        r = send(n_v1);
        if (r) {
            fail_id += r;
            return 1;
        }
    }
    fail_id = 0;
    return 0;
}
