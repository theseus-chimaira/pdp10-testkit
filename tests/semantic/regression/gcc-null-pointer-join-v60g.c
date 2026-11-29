/* The null edge of a pointer representation conversion must define
 * the same result as the nonnull edge. Keep another pointer live
 * across the conversion to expose incorrect register coalescing.
 */
static int words[3];
static char bytes[8];
static volatile int * volatile source;
static volatile unsigned index_value = 1;
volatile unsigned fail_id;

static char *convert(int *p, char *other, unsigned n)
    __attribute__((noinline));
static char *convert(int *p, char *other, unsigned n)
{
    char *result = (char *)p;
    other[n] = 073;
    return result;
}

static short *convert_half(char *p, char *other, unsigned n)
    __attribute__((noinline));
static short *convert_half(char *p, char *other, unsigned n)
{
    short *result = (short *)p;
    other[n] = 074;
    return result;
}

int main(void)
{
    unsigned n = index_value;
    char *p;
    short *q;
    fail_id = 1;
    source = 0;
    p = convert((int *)source, bytes, n);
    if (p || bytes[n] != 073) return 1;
    fail_id = 2;
    source = &words[1];
    p = convert((int *)source, bytes, n);
    if ((int *)p != &words[1] || bytes[n] != 073) return 2;
    fail_id = 3;
    source = 0;
    p = (char *)(int *)source;
    q = convert_half(p, bytes, n);
    if (q || bytes[n] != 074) return 3;
    fail_id = 4;
    source = &words[2];
    p = (char *)(int *)source;
    q = convert_half(p, bytes, n);
    if ((int *)q != &words[2] || bytes[n] != 074) return 4;
    fail_id = 0;
    return 0;
}
