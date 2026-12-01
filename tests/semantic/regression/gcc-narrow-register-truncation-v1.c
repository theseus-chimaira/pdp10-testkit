/* A narrow RTL result does not imply a zero-extended physical AC. */
typedef unsigned long W;
#define NI __attribute__((noinline))
static volatile W seed_v1;
volatile unsigned fail_id;

static unsigned int NI narrow9(unsigned int a, unsigned int b)
{
    return (unsigned char)((unsigned char)a ^ (b << 3));
}

static unsigned int NI narrow18(unsigned int a, unsigned int b)
{
    return (unsigned short)((unsigned short)a ^ (b << 7));
}

static int NI compare9(unsigned int a, unsigned int b, unsigned int c)
{
    return c == (unsigned char)((unsigned char)a ^ (b << 3));
}

static int NI compare18(unsigned int a, unsigned int b, unsigned int c)
{
    return c == (unsigned short)((unsigned short)a ^ (b << 7));
}

int main(void)
{
    W a, b, x, y;
    unsigned i;
    for (i = 0; i < 128; ++i) {
        seed_v1 = i*01234567UL + 0777;
        a = seed_v1;
        b = a ^ 0765432107654UL;
        x = (a ^ (b << 3)) & 0777;
        y = (a ^ (b << 7)) & 0777777;
        fail_id = 1;
        if (narrow9(a,b) != x || !compare9(a,b,x) ||
            compare9(a,b,x | 01000))
            return 1;
        fail_id = 2;
        if (narrow18(a,b) != y || !compare18(a,b,y) ||
            compare18(a,b,y | 01000000))
            return 2;
    }
    fail_id = 0;
    return 0;
}
