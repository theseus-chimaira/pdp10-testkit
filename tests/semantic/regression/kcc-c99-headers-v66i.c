/* codegen-kcc-extra: "-Pc99" */
/* Strict C99 freestanding headers, native nine-bit data model. */
#include <float.h>
#include <limits.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdbool.h>
#include <stdint.h>
#include <iso646.h>
#if !defined(__STDC_HOSTED__) || __STDC_HOSTED__ != 0 || __STDC_VERSION__ != 199901L
#error wrong freestanding dialect
#endif
#if CHAR_BIT != 9 || CHAR_MIN != 0 || CHAR_MAX != 511
#error wrong char limits
#endif
#if defined(INT8_MAX) || defined(INT16_MAX) || defined(INT32_MAX) || defined(INT64_MAX)
#error false exact width types
#endif
#if !__bool_true_false_are_defined || INT_LEAST32_MAX != INT_MAX || INT64_C(123) != 123LL
#error invalid integer macros
#endif
struct named { int size_t; int ptrdiff_t; int va_list; };
static volatile int_least8_t s8 = INT_LEAST8_MIN;
static volatile uint_least16_t u16 = UINT_LEAST16_MAX;
static volatile int_least32_t s32 = INT_LEAST32_MIN;
static volatile intmax_t s64 = INTMAX_MIN;
static volatile uintmax_t u64 = UINTMAX_MAX;
static volatile uint_fast8_t f8 = UINT_FAST8_MAX;
static int varargs(int n, ...)
{
    va_list a, b;
    int x, y, z;
    va_start(a, n);
    x = va_arg(a, int);
    va_copy(b, a);
    y = va_arg(a, int);
    z = va_arg(b, int);
    va_end(b);
    va_end(a);
    return x + y + z;
}
int main(void)
{
    char buf[5];
    void *p = buf + 1;
    uintptr_t u = (uintptr_t)p;
    intptr_t s = (intptr_t)p;
    size_t i = sizeof(struct named);
    ptrdiff_t d = buf + 4 - buf;
    bool b = true;
    unsigned int bits = 5;
    if (sizeof(s8) != 1 or sizeof(u16) != 2 or sizeof(s32) != 4 or sizeof(s64) != 8)
        return 1;
    if (s8 != -256 or u16 != 262143 or s32 != (-34359738367L-1) or
        s64 != (-1180591620717411303423LL-1LL) or u64 != 2361183241434822606847ULL)
        return 2;
    if (f8 != 68719476735U or INT_FAST16_MAX != INT_MAX or INT_FAST64_MAX != LLONG_MAX)
        return 3;
    if ((void *)u != p or (void *)s != p or i != 12 or d != 4 or offsetof(struct named, va_list) != 8)
        return 4;
    if (not b or false or (3 bitand 1) != 1 or (1 bitor 2) != 3 or (3 xor 1) != 2)
        return 5;
    bits and_eq 3; bits or_eq 2; bits xor_eq 1;
    if (bits not_eq 2 or (compl 0U) != UINT_MAX)
        return 6;
    if (varargs(2, 10, 7) != 24 or FLT_RADIX != 2 or FLT_MANT_DIG != 27)
        return 7;
    if (UINT32_C(4000000000) != 4000000000U or UINT64_C(18446744073709551615) != 18446744073709551615ULL)
        return 8;
    return 0;
}
