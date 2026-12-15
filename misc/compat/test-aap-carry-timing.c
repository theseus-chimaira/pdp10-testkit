/* Type 166 carry timing: compare the parallel wave implementation
 * with an independent bit-by-bit arrival-time calculation.
 * Timing constants are nominal engineering references, not a
 * measured guarantee for a particular physical processor. */
#include "apr.c"

static int maximum(int a, int b)
{
    return a > b ? a : b;
}

static int oracle(word partial, word seeds, int first)
{
    int arrival = -1;
    int end = 40;
    unsigned int bit;

    for (bit = 0; bit <= 36; ++bit) {
        int direct = (seeds >> bit) & 1 ? first : -1;
        int early = direct;
        int late = arrival;
        int value = (partial >> bit) & 1;

        /* Two arrivals can meet at a halfword boundary. Process
         * both in time order; a carry-out occurs on a 1->0 flip. */
        if (early < 0 || (late >= 0 && late < early)) {
            int temp = early;
            early = late;
            late = temp;
        }
        arrival = -1;
        if (early >= 0) {
            end = maximum(end, early + 25);
            if (value && bit < 36)
                arrival = early + 20;
            value ^= 1;
        }
        if (late >= 0) {
            end = maximum(end, late + 25);
            if (value && bit < 36)
                arrival = late + 20;
        }
    }
    return end + 25;
}

static void check(word partial, word seeds, int first)
{
    int got = ar_carry_delay(partial, seeds, first);
    int expected = oracle(partial, seeds, first);
    if (got != expected || got < 65 || got > 770) {
        fprintf(stderr, "partial=%012llo seeds=%013llo: %d != %d\n",
                (unsigned long long)partial,
                (unsigned long long)seeds, got, expected);
        exit(1);
    }
}

static uint64_t rng = 166;

static word random_word(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng & FW;
}

int main(void)
{
    unsigned int i, j;
    /* Explicit source-derived endpoints and an active long chain. */
    if (ar_carry_delay(0, 0, 20) != 65 ||
        ar_carry_delay(0, 1, 0) != 65 ||
        ar_carry_delay(0, FCRY, 20) != 70 ||
        ar_carry_delay(FW, 1, 0) != 770)
        return 1;
    for (i = 0; i <= 36; ++i) {
        word low = ((word)1 << i) - 1;
        check(low, 1, 0);
        check(low, 01000001, 0);
        check(low, FCRY, 20);
    }
    for (i = 0; i < 256; ++i)
        for (j = 0; j < 256; ++j)
            check(i ^ j, (word)(i & j) << 1, 20);
    for (i = 0; i < 100000; ++i) {
        word a = random_word();
        word b = random_word();
        check(a ^ b, (a & b) << 1, 20);
        check(a, 1, 0);
        check(a, 01000001, 0);
    }
    puts("AAP carry arrival-time oracle: PASS");
    return 0;
}
