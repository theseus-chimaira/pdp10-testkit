#include <float.h>
#include <limits.h>
#if CHAR_BIT < 8 || INT_MAX < 32767 || LLONG_MAX < 9223372036854775807LL
#error incomplete integer limits
#endif
#if ULLONG_MAX < 18446744073709551615ULL || FLT_MANT_DIG < 6
#error incomplete numeric limits
#endif
#if CHAR_MIN != 0 && CHAR_MIN != SCHAR_MIN
#error inconsistent plain char limits
#endif
#if CHAR_MAX != SCHAR_MAX && CHAR_MAX != UCHAR_MAX
#error inconsistent plain char limits
#endif
#if MB_LEN_MAX < 1 || SHRT_MIN >= 0 || USHRT_MAX < 65535
#error incomplete basic limits
#endif
static volatile float f = 1.5F;
static volatile double d = 1.5;
int main(void) {
    if (f < FLT_MIN || f > FLT_MAX || d < DBL_MIN || d > DBL_MAX) return 1;
    if ((unsigned char)-1 != UCHAR_MAX || (unsigned long long)-1 != ULLONG_MAX) return 2;
    return 0;
}
