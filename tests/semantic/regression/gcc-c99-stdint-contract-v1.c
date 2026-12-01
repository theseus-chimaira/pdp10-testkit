/* codegen-gcc-extra: "-std=c99" "-pedantic-errors" "-ffreestanding" */
#include <stdint.h>
#include <stddef.h>
#include <stdint.h>

#if defined(INT8_MAX) || defined(INT16_MAX) || defined(INT32_MAX) || defined(INT64_MAX) || defined(UINT8_MAX) || defined(UINT16_MAX) || defined(UINT32_MAX) || defined(UINT64_MAX)
#error false exact-width types
#endif
#if INT_LEAST8_MIN != -256 || INT_LEAST8_MAX != 255 || UINT_LEAST8_MAX != 511
#error wrong least8 limits
#endif
#if INT_LEAST16_MIN != -131072 || INT_LEAST16_MAX != 131071 || UINT_LEAST16_MAX != 262143
#error wrong least16 limits
#endif
#if INT_LEAST32_MIN != (-34359738367-1) || INT_LEAST32_MAX != 34359738367 || UINT_LEAST32_MAX != 68719476735U
#error wrong least32 limits
#endif
#if INT_LEAST64_MAX != LLONG_MAX || INT_LEAST64_MIN != LLONG_MIN || UINT_LEAST64_MAX != ULLONG_MAX
#error wrong least64 limits
#endif
#if INT_FAST8_MIN != INT_MIN || INT_FAST16_MAX != INT_MAX || UINT_FAST32_MAX != UINT_MAX || INT_FAST64_MAX != LLONG_MAX || UINT_FAST64_MAX != ULLONG_MAX
#error wrong fast limits
#endif
#if INTPTR_MIN != INT_MIN || INTPTR_MAX != INT_MAX || UINTPTR_MAX != UINT_MAX || PTRDIFF_MIN != LONG_MIN || PTRDIFF_MAX != LONG_MAX || SIZE_MAX != ULONG_MAX
#error wrong pointer and size limits
#endif
#if WCHAR_MIN != INT_MIN || WCHAR_MAX != INT_MAX
#error wrong wchar limits
#endif
#define TYPE_IS(expr,type) __builtin_types_compatible_p(__typeof__(expr),type)
#define ASSERT(name,cond) typedef char name[(cond)?1:-1]
ASSERT(least8_type, TYPE_IS((int_least8_t)0,signed char));
ASSERT(least16_type, TYPE_IS((uint_least16_t)0,unsigned short));
ASSERT(least32_type, TYPE_IS((int_least32_t)0,int));
ASSERT(least64_type, TYPE_IS((uint_least64_t)0,unsigned long long));
ASSERT(fast8_type, TYPE_IS((int_fast8_t)0,int));
ASSERT(fast16_type, TYPE_IS((uint_fast16_t)0,unsigned int));
ASSERT(fast32_type, TYPE_IS((int_fast32_t)0,int));
ASSERT(fast64_type, TYPE_IS((int_fast64_t)0,long long));
ASSERT(intmax_type, TYPE_IS((intmax_t)0,long long));
ASSERT(uintmax_type, TYPE_IS((uintmax_t)0,unsigned long long));
ASSERT(least8_limit, TYPE_IS(UINT_LEAST8_MAX,int));
ASSERT(least16_limit, TYPE_IS(UINT_LEAST16_MAX,int));
ASSERT(least32_limit, TYPE_IS(UINT_LEAST32_MAX,unsigned int));
ASSERT(least64_limit, TYPE_IS(UINT_LEAST64_MAX,unsigned long long));
ASSERT(size_limit, TYPE_IS(SIZE_MAX,size_t));
ASSERT(diff_limit, TYPE_IS(PTRDIFF_MAX,ptrdiff_t));
ASSERT(wchar_limit, TYPE_IS(WCHAR_MAX,wchar_t));
ASSERT(int8_constant, TYPE_IS(INT8_C(127),int));
ASSERT(uint8_constant, TYPE_IS(UINT8_C(511),int));
ASSERT(int16_constant, TYPE_IS(INT16_C(32767),int));
ASSERT(uint16_constant, TYPE_IS(UINT16_C(262143),int));
ASSERT(int32_constant, TYPE_IS(INT32_C(2147483647),int));
ASSERT(uint32_constant, TYPE_IS(UINT32_C(4294967295),unsigned int));
ASSERT(int64_constant, TYPE_IS(INT64_C(9223372036854775807),long long));
ASSERT(uint64_constant, TYPE_IS(UINT64_C(18446744073709551615),unsigned long long));
ASSERT(intmax_constant, TYPE_IS(INTMAX_C(123),intmax_t));
ASSERT(uintmax_constant, TYPE_IS(UINTMAX_C(123),uintmax_t));
ASSERT(pointer_storage, sizeof(uintptr_t)==sizeof(void *));
ASSERT(wide_storage, sizeof(uintmax_t)==8);
static volatile uintmax_t value=UINTMAX_MAX;
static volatile int_least8_t smallest=INT_LEAST8_MIN;
static volatile uint_least16_t narrow=UINT_LEAST16_MAX;
int main(void)
{
    char bytes[8];
    int words[2];
    void *p;
    volatile uintptr_t u;
    volatile intptr_t s;
    int i;
    if (value!=(uintmax_t)-1 || smallest!=-256 || narrow!=262143) return 1;
    for (i=0;i<8;i++) {
        p=bytes+i; u=(uintptr_t)p; s=(intptr_t)p;
        if ((void *)u!=p || (void *)s!=p) return 2;
    }
    p=words+1; u=(uintptr_t)p; s=(intptr_t)p;
    if ((void *)u!=p || (void *)s!=p) return 3;
    return 0;
}
