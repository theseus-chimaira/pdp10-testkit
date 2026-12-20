/* Exercise a legacy cursor with exactly one register slot remaining.
   A one-word stack address need not have zero low address bits. */
#include <varargs.h>
#define NI __attribute__((noinline))
volatile unsigned fail_id;
extern __SIZE_TYPE__ strlen(const char *);
static unsigned NI to_hex(unsigned n) {
    static char hex[] = "0123456789abcdef";
    if (n > 15) return 0;
    return hex[n];
}
static int NI check(a,b,c,va_alist) int a,b,c; va_dcl {
    va_list ap;
    char *format;
    va_start(ap);
    format = va_arg(ap, char *);
    if (strlen(format) != 4) return 1;
    while (*format)
        if (*format++ != to_hex(va_arg(ap, int))) return 2;
    va_end(ap);
    return 0;
}
static int NI call(unsigned depth) {
    volatile unsigned keep=depth;
    int r = check(1,2,3,"4567",4,5,6,7);
    if (r) return r;
    if (depth) r=call(depth-1);
    return keep==depth ? r : 3;
}
int main(void) { fail_id=call(7); return fail_id; }
