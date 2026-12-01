/* Exercise prefix and postfix negative adjustment of register pointers.
 * Check both the old and new values at every native byte position. */
static unsigned char bytes[32];
static short halves[32];

static int chars(unsigned char *base, unsigned char *p, int i)
{
    unsigned char *old = p--;
    if (old != base + i || *old != i + 10 || p != base + i - 1)
        return 0;
    if (--p != base + i - 2 || *p != i + 8)
        return 0;
    return p - base == i - 2;
}

static int shorts(short *base, short *p, int i)
{
    short *old = p--;
    if (old != base + i || *old != i - 20 || p != base + i - 1)
        return 0;
    if (--p != base + i - 2 || *p != i - 22)
        return 0;
    return p - base == i - 2;
}

int main(void)
{
    int i;
    for (i = 0; i < 32; ++i) {
        bytes[i] = (unsigned char)(i + 10);
        halves[i] = (short)(i - 20);
    }
    for (i = 2; i < 32; ++i) {
        if (!chars(bytes, bytes + i, i)) return 1;
        if (!shorts(halves, halves + i, i)) return 2;
    }
    return 0;
}
