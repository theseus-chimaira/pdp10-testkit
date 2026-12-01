/* codegen-gcc-extra: "-std=iso9899:1999" "-pedantic-errors" "-ffreestanding" */
/* The preprocessing and compiled expression must use the same wide
   target precision, not the host word size. */
#include <limits.h>
#ifdef __LONG_LONG_72BIT__
#define WIDTH 72
#else
#define WIDTH 71
#endif
#define SIGNBIT (1ULL << (WIDTH-1))
#define TOP (SIGNBIT | (SIGNBIT-1))
#if LLONG_MAX != SIGNBIT-1 || ULLONG_MAX != TOP
#error inconsistent limits
#endif
#if ULLONG_MAX+1U != 0 || ~0U != TOP
#error incorrect unsigned mask
#endif
#if ((1ULL<<64)-1U)+1U != (1ULL<<64)
#error missing upper word carry
#endif
#if (SIGNBIT / (1ULL<<35)) != (1ULL<<(WIDTH-36))
#error incorrect wide quotient
#endif
#if ((SIGNBIT+127U) % (1ULL<<64)) != 127U
#error incorrect wide remainder
#endif
#if (1 ? -1 : (1U / 0)) < 0
#error lost unsigned type of unevaluated operand
#endif
#if !((!0U - 2) < 0)
#error logical not must produce a signed value
#endif
#if 0 && (1/0)
#error evaluated short circuit operand
#endif
#if 1 || (LLONG_MAX+1)
#define PREPROCESS_OK 1
#endif

static volatile unsigned long long value = TOP;
int main(void)
{
    if (!PREPROCESS_OK || value != ULLONG_MAX) return 1;
    if (value+1ULL != 0 || (value>>64) != (TOP>>64)) return 2;
    if ((value/((1ULL<<35)+1)) != (TOP/((1ULL<<35)+1))) return 3;
    return 0;
}
