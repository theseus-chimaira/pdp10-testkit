/* A zero low35 word does not mean that a wide constant is zero. */
static volatile long long x = 34359738373LL;
static volatile unsigned long long y = 68719476743ULL;
static volatile long long dst[2];
static volatile int index_v67a = 1;

static long long subpos(long long v) { return v - 34359738368LL; }
static long long subneg(long long v) { return v - (-68719476736LL); }
static unsigned long long subunsigned(unsigned long long v)
{
    return v - 68719476736ULL;
}
static long long store(volatile long long *p, long long v)
{
    return *p = v;
}
static long long inc(volatile long long *p) { return ++*p; }
static long long dec(volatile long long *p) { return (*p)--; }
int main(void)
{
    if (subpos(x) != 5LL) return 1;
    if (subneg(x) != 103079215109LL) return 2;
    if (subunsigned(y) != 7ULL) return 3;
    if (x - 0LL != x) return 4;
    if (store(&dst[index_v67a], -34359738373LL) != -34359738373LL)
        return 5;
    if (dst[1] != -34359738373LL || dst[0] != 0LL) return 6;
    if (store(&dst[index_v67a], 68719476737LL) != 68719476737LL)
        return 7;
    if (dst[1] != 68719476737LL || dst[0] != 0LL) return 8;
    if (inc(&dst[index_v67a]) != 68719476738LL) return 9;
    if (dec(&dst[index_v67a]) != 68719476738LL) return 10;
    if (dst[1] != 68719476737LL || dst[0] != 0LL) return 11;
    return 0;
}
