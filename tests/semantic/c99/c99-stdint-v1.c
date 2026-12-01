#include <stdint.h>
#include <limits.h>
#if INT_LEAST8_MAX < 127 || UINT_LEAST16_MAX < 65535 || INT_LEAST32_MAX < 2147483647L
#error missing least-width limits
#endif
#if INTMAX_MAX < 9223372036854775807LL || UINTMAX_MAX < 18446744073709551615ULL
#error missing maximum-width limits
#endif
#if INT64_C(123) != 123 || UINT64_C(18446744073709551615) != 18446744073709551615ULL
#error broken integer constant macros
#endif
static volatile int_least8_t a=INT_LEAST8_MIN;
static volatile uint_least16_t b=UINT_LEAST16_MAX;
static volatile int_fast32_t c=INT_FAST32_MAX;
static volatile uintmax_t d=UINTMAX_MAX;
int main(void) {
    if (a>=0 || b<65535 || c<2147483647L || d!=(uintmax_t)-1) return 1;
#if defined(UINTPTR_MAX) && defined(INTPTR_MAX)
    { char x[2]; void *p=x+1; uintptr_t u=(uintptr_t)p; intptr_t s=(intptr_t)p;
      if ((void *)u!=p || (void *)s!=p) return 2; }
#endif
    return 0;
}
