/* Native byte loads zero-extend. Equal-width casts must not add another
 * mask, but narrowing arithmetic and signed promotion still need it. */
static volatile unsigned char bytes[2];
static volatile unsigned int word;

unsigned int plain(const volatile char *p)
{
    return (unsigned char)*p;
}
unsigned int qual(const volatile unsigned char *p)
{
    return (unsigned char)*p;
}
unsigned int signed_byte(const volatile signed char *p)
{
    return (unsigned char)*p;
}
unsigned int next(const volatile unsigned char **p)
{
    return (unsigned char)*(*p)++;
}
unsigned int narrow(unsigned int x)
{
    return (unsigned char)x;
}
unsigned int arith(unsigned char x)
{
    return (unsigned char)(x + 0400);
}
int signed_promote(const volatile signed char *p)
{
    return *p;
}

int main(void)
{
    const volatile unsigned char *p;
    unsigned int i;
    int expected;
    for (i = 0; i <= 0777U; ++i) {
        bytes[0] = (unsigned char)i;
        bytes[1] = (unsigned char)(i ^ 0777U);
        p = bytes;
        if (plain((const volatile char *)bytes) != i) return 1;
        if (qual(bytes) != i) return 2;
        if (signed_byte((const volatile signed char *)bytes) != i) return 3;
        if (next(&p) != i || p != bytes + 1) return 4;
        if (next(&p) != (i ^ 0777U) || p != bytes + 2) return 5;
        word = 0123456700000UL | i;
        if (narrow(word) != i) return 6;
        if (arith(bytes[0]) != ((i + 0400U) & 0777U)) return 7;
        expected = i < 0400U ? (int)i : (int)i - 01000;
        if (signed_promote((const volatile signed char *)bytes) != expected)
            return 8;
    }
    return 0;
}
