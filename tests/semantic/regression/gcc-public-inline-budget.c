/* Repeated public inline calls must preserve the out-of-line ABI and
   all observable side effects when only some copies are expanded. */
extern void abort(void);

static volatile unsigned int seed = 3;
static volatile unsigned int observed;

__inline__ unsigned int
mix(unsigned int x)
{
    unsigned int y = x + 1;
    x += y;
    y += 3;
    x ^= y;
    y ^= x;
    x += 2 * y;
    y += x;
    x += 5;
    y ^= 17;
    x ^= y;
    y += 7;
    x += y;
    y ^= x >> 2;
    x += y;
    y += 19;
    x ^= y;
    observed += x & 7;
    return x + y;
}

unsigned int (*volatile indirect)(unsigned int) = mix;

int
main(void)
{
    unsigned int x = seed;
    unsigned int sum = 0;
    sum += mix(x);
    sum += mix(x + 1);
    sum += mix(x + 2);
    sum += mix(x + 3);
    sum += mix(x + 4);
    sum += mix(x + 5);
    sum += mix(x + 6);
    sum += mix(x + 7);
    sum += indirect(x + 8);
    if (sum != 2163U || observed != 39U)
        abort();
    return 0;
}
