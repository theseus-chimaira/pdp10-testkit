/* Reduce independent incoming word arguments across an opaque call.
   Cover both fixed and dynamic stack frames and a repeated argument
   that cannot be consumed early as an independent single-use value. */
extern void abort(void);

static volatile unsigned int seed = 7;
static volatile unsigned int calls;

void __attribute__((noinline))
sink(void *slot)
{
    *(volatile unsigned int *)slot = 13;
    ++calls;
}

unsigned int __attribute__((noinline))
plain(unsigned int a, unsigned int b, unsigned int c, unsigned int d,
      unsigned int e, unsigned int f)
{
    unsigned int slot;
    sink(&slot);
    return a + b + c + d + e + f;
}

unsigned int __attribute__((noinline))
dynamic(unsigned int a, unsigned int b, unsigned int c, unsigned int d,
        unsigned int e, unsigned int f, unsigned int g, unsigned int h)
{
    sink(__builtin_alloca(8));
    return a + b + c + d + e + f + g + h;
}

unsigned int __attribute__((noinline))
repeated(unsigned int a, unsigned int b, unsigned int c, unsigned int d)
{
    unsigned int slot;
    sink(&slot);
    return a + b + c + d + a;
}

int
main(void)
{
    unsigned int x = seed;
    if (plain(x, 2, 3, 4, 5, 6) != 27)
        abort();
    if (dynamic(x, 2, 3, 4, 5, 6, 8, 9) != 44)
        abort();
    if (repeated(x, 2, 3, 4) != 23 || calls != 3)
        abort();
    return 0;
}
