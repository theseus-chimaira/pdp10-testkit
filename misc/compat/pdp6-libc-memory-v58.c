/* Focused C ABI regression for the shared nine-bit memory routines.
 * The expected arrays are derived from index formulas, never libc.
 * All tests use ordinary canonical local C character pointers.
 */
#include <string.h>

static unsigned char src[80], dst[80];
static const unsigned int lengths[] = {0, 1, 3, 4, 7, 16, 17, 31, 63};
volatile unsigned int fail_id;

static unsigned int value(unsigned int i)
{
    return (i * 13U + 129U) & 0777U;
}

int main(void)
{
    unsigned int a, b, j, k, n, expected;
    for (a = 0; a < 4; ++a) {
        for (b = 0; b < 4; ++b) {
            for (k = 0; k < sizeof(lengths) / sizeof(lengths[0]); ++k) {
                n = lengths[k];
                fail_id = 1;
                for (j = 0; j < 80; ++j) {
                    src[j] = (unsigned char)value(j);
                    dst[j] = 0123;
                }
                if (memcpy(dst+a, src+b, n) != dst+a) return 1;
                for (j = 0; j < 80; ++j) {
                    expected = j >= a && j < a+n ? value(b+j-a) : 0123U;
                    if (dst[j] != expected || src[j] != value(j)) return 2;
                }
                fail_id = 2;
                if (memcmp(dst+a, src+b, n) != 0) return 3;
                if (n != 0) {
                    unsigned char old = src[b+n-1];
                    dst[a+n-1] = 0;
                    src[b+n-1] = 0777;
                    if (memcmp(dst+a, src+b, n) >= 0 ||
                        memcmp(src+b, dst+a, n) <= 0) return 4;
                    src[b+n-1] = old;
                }
                fail_id = 3;
                expected = b & 1 ? 0777U : 0400U;
                if (memset(dst+a, expected, n) != dst+a) return 5;
                for (j = 0; j < n; ++j)
                    if (dst[a+j] != expected) return 6;
                if ((a != 0 && dst[a-1] != 0123) || dst[a+n] != 0123)
                    return 7;
                fail_id = 4;
                for (j = 0; j < 80; ++j) dst[j] = (unsigned char)value(j);
                if (memmove(dst+a, dst+b, n) != dst+a) return 8;
                for (j = 0; j < 80; ++j) {
                    expected = value(j >= a && j < a+n ? b+j-a : j);
                    if (dst[j] != expected) return 9;
                }
            }
        }
    }
    fail_id = 0;
    return 0;
}
