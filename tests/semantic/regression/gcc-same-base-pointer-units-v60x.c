/* Same-base cancellation must preserve C storage units, not machine
 * addresses.  Test folded and evaluated expressions independently. */
#include "insns.h"
#include "pdp10-types.h"

struct row { int a, b, c; };
struct aligned_row { int a, b; } __attribute__((aligned(32)));
static struct row rows[12];
static struct aligned_row aligned_rows[12];
static int words[48];
static short halves[48];
static unsigned char bytes[48];
static short16 exact16[48];
static pdp10_uint32_t exact32[48];
static char6 six[48];
static char7 seven[48];
static char8 eight[48];
static volatile int vi, vj, calls;
volatile unsigned fail_id;

#define NOINLINE __attribute__((noinline))
#define CHECK(n, cond) do { fail_id = (n); if (!(cond)) return 1; } while (0)

static int NOINLINE next_index(int n)
{
    ++calls;
    return n;
}

/* Use static constant expressions as well as runtime return values. */
static const int folded[] = {
    &words[9] - &words[2],
    &halves[2] - &halves[9],
    &bytes[9] - &bytes[2],
    &rows[9] - &rows[2],
    (char *)&rows[9] - (char *)&rows[2],
    (char *)&aligned_rows[2] - (char *)&aligned_rows[9],
    &exact16[9] - &exact16[2],
    &exact32[2] - &exact32[9],
    &six[9] - &six[2],
    &seven[2] - &seven[9],
    &eight[9] - &eight[2]
};

int main(void)
{
    int i, j;
    CHECK(1, folded[0] == 7 && folded[1] == -7 && folded[2] == 7);
    CHECK(2, folded[3] == 7 && folded[4] == 84 && folded[5] == -224);
    CHECK(3, folded[6] == 7 && folded[7] == -7);
    CHECK(4, folded[8] == 7 && folded[9] == -7 && folded[10] == 7);
    for (i = 1; i < 10; i += 2) {
        for (j = 0; j < 11; j += 3) {
            vi = i; vj = j;
            CHECK(5, &words[vi] - &words[vj] == i-j);
            CHECK(6, &halves[vi] - &halves[vj] == i-j);
            CHECK(7, &bytes[vi] - &bytes[vj] == i-j);
            CHECK(8, &rows[vi] - &rows[vj] == i-j);
            CHECK(9, (char *)&rows[vi] - (char *)&rows[vj] == 12*(i-j));
            CHECK(10, (char *)&aligned_rows[vi] - (char *)&aligned_rows[vj] == 32*(i-j));
            CHECK(11, (char *)&words[vi] - (char *)&words[vj] == 4*(i-j));
            CHECK(12, (char *)&halves[vi] - (char *)&halves[vj] == 2*(i-j));
            CHECK(13, &exact16[vi] - &exact16[vj] == i-j);
            CHECK(14, &exact32[vi] - &exact32[vj] == i-j);
            CHECK(15, &six[vi] - &six[vj] == i-j);
            CHECK(16, &seven[vi] - &seven[vj] == i-j);
            CHECK(17, &eight[vi] - &eight[vj] == i-j);
        }
    }
    calls = 0;
    CHECK(18, &rows[next_index(2)] - &rows[next_index(9)] == -7 && calls == 2);
    calls = 0;
    CHECK(19, (char *)&words[next_index(9)] - (char *)&words[next_index(2)] == 28 && calls == 2);
    fail_id = 0;
    return 0;
}
