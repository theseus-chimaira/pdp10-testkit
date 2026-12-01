/* Keep the adjusted pointer live while generating another expression.
 * Exercise every native byte position and several whole-word crossings.
 * The index and original pointer remain valid in real array objects. */
static unsigned char bytes[64];
static short halves[64];

static int v1(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 1) == q + 1 &&
           *(unsigned char *)(p - 1) == value &&
           (unsigned char *)(p - 1) - q == 1;
}

static int v2(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 2) == q + 1 &&
           *(unsigned char *)(p - 2) == value &&
           (unsigned char *)(p - 2) - q == 1;
}

static int v3(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 3) == q + 1 &&
           *(unsigned char *)(p - 3) == value &&
           (unsigned char *)(p - 3) - q == 1;
}

static int v4(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 4) == q + 1 &&
           *(unsigned char *)(p - 4) == value &&
           (unsigned char *)(p - 4) - q == 1;
}

static int v7(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 7) == q + 1 &&
           *(unsigned char *)(p - 7) == value &&
           (unsigned char *)(p - 7) - q == 1;
}

static int v8(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 8) == q + 1 &&
           *(unsigned char *)(p - 8) == value &&
           (unsigned char *)(p - 8) - q == 1;
}

static int v17(void *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 17) == q + 1 &&
           *(unsigned char *)(p - 17) == value &&
           (unsigned char *)(p - 17) - q == 1;
}

static int c1(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 1) == q + 1 &&
           *(unsigned char *)(p - 1) == value &&
           (unsigned char *)(p - 1) - q == 1;
}

static int c2(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 2) == q + 1 &&
           *(unsigned char *)(p - 2) == value &&
           (unsigned char *)(p - 2) - q == 1;
}

static int c3(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 3) == q + 1 &&
           *(unsigned char *)(p - 3) == value &&
           (unsigned char *)(p - 3) - q == 1;
}

static int c4(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 4) == q + 1 &&
           *(unsigned char *)(p - 4) == value &&
           (unsigned char *)(p - 4) - q == 1;
}

static int c7(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 7) == q + 1 &&
           *(unsigned char *)(p - 7) == value &&
           (unsigned char *)(p - 7) - q == 1;
}

static int c8(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 8) == q + 1 &&
           *(unsigned char *)(p - 8) == value &&
           (unsigned char *)(p - 8) - q == 1;
}

static int c17(unsigned char *p, unsigned char *q, int value)
{
    return (unsigned char *)(p - 17) == q + 1 &&
           *(unsigned char *)(p - 17) == value &&
           (unsigned char *)(p - 17) - q == 1;
}

static int h1(short *p, short *q, int value)
{
    return (short *)(p - 1) == q + 1 &&
           *(short *)(p - 1) == value &&
           (short *)(p - 1) - q == 1;
}

static int h2(short *p, short *q, int value)
{
    return (short *)(p - 2) == q + 1 &&
           *(short *)(p - 2) == value &&
           (short *)(p - 2) - q == 1;
}

static int h3(short *p, short *q, int value)
{
    return (short *)(p - 3) == q + 1 &&
           *(short *)(p - 3) == value &&
           (short *)(p - 3) - q == 1;
}

static int h4(short *p, short *q, int value)
{
    return (short *)(p - 4) == q + 1 &&
           *(short *)(p - 4) == value &&
           (short *)(p - 4) - q == 1;
}

static int h7(short *p, short *q, int value)
{
    return (short *)(p - 7) == q + 1 &&
           *(short *)(p - 7) == value &&
           (short *)(p - 7) - q == 1;
}

static int h8(short *p, short *q, int value)
{
    return (short *)(p - 8) == q + 1 &&
           *(short *)(p - 8) == value &&
           (short *)(p - 8) - q == 1;
}

static int h17(short *p, short *q, int value)
{
    return (short *)(p - 17) == q + 1 &&
           *(short *)(p - 17) == value &&
           (short *)(p - 17) - q == 1;
}

int main(void)
{
    int i, j;
    for (i=0; i<64; ++i) {
        bytes[i] = (unsigned char)(i + 11);
        halves[i] = (short)(i - 29);
    }
    for (j=18; j<30; ++j) {
        if (!v1(bytes+j, bytes+j-1-1, bytes[j-1])) return 1;
        if (!v2(bytes+j, bytes+j-2-1, bytes[j-2])) return 2;
        if (!v3(bytes+j, bytes+j-3-1, bytes[j-3])) return 3;
        if (!v4(bytes+j, bytes+j-4-1, bytes[j-4])) return 4;
        if (!v7(bytes+j, bytes+j-7-1, bytes[j-7])) return 7;
        if (!v8(bytes+j, bytes+j-8-1, bytes[j-8])) return 8;
        if (!v17(bytes+j, bytes+j-17-1, bytes[j-17])) return 17;
        if (!c1(bytes+j, bytes+j-1-1, bytes[j-1])) return 21;
        if (!c2(bytes+j, bytes+j-2-1, bytes[j-2])) return 22;
        if (!c3(bytes+j, bytes+j-3-1, bytes[j-3])) return 23;
        if (!c4(bytes+j, bytes+j-4-1, bytes[j-4])) return 24;
        if (!c7(bytes+j, bytes+j-7-1, bytes[j-7])) return 27;
        if (!c8(bytes+j, bytes+j-8-1, bytes[j-8])) return 28;
        if (!c17(bytes+j, bytes+j-17-1, bytes[j-17])) return 37;
        if (!h1(halves+j, halves+j-1-1, halves[j-1])) return 41;
        if (!h2(halves+j, halves+j-2-1, halves[j-2])) return 42;
        if (!h3(halves+j, halves+j-3-1, halves[j-3])) return 43;
        if (!h4(halves+j, halves+j-4-1, halves[j-4])) return 44;
        if (!h7(halves+j, halves+j-7-1, halves[j-7])) return 47;
        if (!h8(halves+j, halves+j-8-1, halves[j-8])) return 48;
        if (!h17(halves+j, halves+j-17-1, halves[j-17])) return 57;
    }
    return 0;
}
