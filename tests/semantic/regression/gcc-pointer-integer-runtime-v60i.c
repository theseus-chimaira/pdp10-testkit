/* A pointer cast to unsigned long is a complete machine word.
 * Integer carry/borrow must not become an address relocation.
 * Volatile reference words prevent the two computations being folded
 * into the same relocatable constant.
 */
static char bytes[8];
static unsigned short halves[4];
static unsigned long words[4];
static volatile unsigned long raw;
volatile unsigned fail_id;

static unsigned long byte_minus(void)
{
    unsigned long p = (unsigned long)&bytes[0];
    return p - 0777777UL;
}

static unsigned long half_plus(void)
{
    unsigned long p = (unsigned long)&halves[0];
    return p + 0777777UL;
}

static unsigned long word_minus(void)
{
    unsigned long p = (unsigned long)&words[0];
    return p - 0777777UL;
}

int main(void)
{
    fail_id = 1;
    raw = (unsigned long)&bytes[0];
    if (byte_minus() != raw - 0777777UL) return 1;
    fail_id = 2;
    raw = (unsigned long)&halves[0];
    if (half_plus() != raw + 0777777UL) return 2;
    fail_id = 3;
    raw = (unsigned long)&words[0];
    if (word_minus() != raw - 0777777UL) return 3;
    fail_id = 0;
    return 0;
}
