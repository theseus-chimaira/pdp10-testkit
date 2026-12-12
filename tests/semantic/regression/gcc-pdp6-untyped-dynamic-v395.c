/* Exercise exact variable-sized stack argument copying and paired returns.
   Each reference uses independently known values, not the forwarding code. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a = 1, b = 2, c = 3, d = 4;
static volatile unsigned e = 5, f = 6, g = 7;
static volatile unsigned bytes;
static volatile unsigned long long wide = 0x123456789abULL;

static unsigned NI target7(unsigned p, unsigned q, unsigned r, unsigned s,
                           unsigned t, unsigned u, unsigned v)
{
    return p + 3*q + 5*r + 7*s + 11*t + 13*u + 17*v;
}

static unsigned NI forward7(unsigned p, unsigned q, unsigned r, unsigned s,
                            unsigned t, unsigned u, unsigned v)
{
    void *args = __builtin_apply_args();
    void *result = __builtin_apply((void (*)())target7, args, bytes);
    __builtin_return(result);
}

static unsigned NI target4(unsigned p, unsigned q, unsigned r, unsigned s)
{
    return p + 3*q + 5*r + 7*s;
}

static unsigned NI forward4(unsigned p, unsigned q, unsigned r, unsigned s)
{
    void *args = __builtin_apply_args();
    void *result = __builtin_apply((void (*)())target4, args, bytes);
    __builtin_return(result);
}

static unsigned long long NI targetwide(unsigned p, unsigned q, unsigned r,
                                       unsigned long long x, unsigned t)
{
    return x + p + 3*q + 5*r + 11*t;
}

static unsigned long long NI forwardwide(unsigned p, unsigned q, unsigned r,
                                        unsigned long long x, unsigned t)
{
    void *args = __builtin_apply_args();
    /* Three scalar registers and one word of the wide pair fill the AC
       window; the rest of the pair and the last scalar are stack words. */
    void *result = __builtin_apply((void (*)())targetwide, args, bytes);
    __builtin_return(result);
}

int main(void)
{
    fail_id = 2;
    if (target7(a,b,c,d,e,f,g) != 302U) return 2;
    if (target4(a,b,c,d) != 50U) return 2;
    if (targetwide(a,b,c,wide,e) != 0x123456789f8ULL) return 2;
    fail_id = 1;
    bytes = 3 * sizeof(unsigned);
    if (forward7(a,b,c,d,e,f,g) != 302U) return 1;
    bytes = 0;
    if (forward4(a,b,c,d) != 50U) return 1;
    bytes = 2 * sizeof(unsigned);
    if (forwardwide(a,b,c,wide,e) != 0x123456789f8ULL) return 1;
    fail_id = 0;
    return 0;
}
