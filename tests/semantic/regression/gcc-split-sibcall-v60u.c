/* Split wide incoming arguments have a private register home above
 * the original caller-owned argument block.  A sibling call must not
 * count that home as outgoing space or use its displaced return PC.
 * Distinct values also exercise overlapping incoming/outgoing slots. */
extern void abort(void);
typedef unsigned long long U;
#define NOINLINE __attribute__((noinline))
#define WIDE 0123456701234567ULL
volatile unsigned fail_id;
static volatile unsigned observed;
static volatile U wide_input = WIDE;
static volatile unsigned input = 17;

static unsigned NOINLINE
sink_full(unsigned a, unsigned b, unsigned c, unsigned d,
          U v, unsigned e)
{
    if (a != 1 || b != 2 || c != 3 || d != 4 || v != WIDE || e != 17)
        abort();
    return ++observed;
}

static unsigned NOINLINE
sink_split(unsigned a, unsigned b, unsigned c, U v,
           unsigned d, unsigned e)
{
    if (a != 1 || b != 2 || c != 3 || d != 4 || v != WIDE || e != 17)
        abort();
    return ++observed;
}

static unsigned NOINLINE
forward_full(unsigned a, unsigned b, unsigned c, U v,
             unsigned d, unsigned e)
{
    return sink_full(a, b, c, d, v, e);
}

static unsigned NOINLINE
forward_split(unsigned a, unsigned b, unsigned c, U v,
              unsigned d, unsigned e)
{
    return sink_split(a, b, c, v, d, e);
}

/* Only two physical stack words arrive, despite three words of
 * homed parameters.  sink_full needs three; a tail jump is illegal. */
static unsigned NOINLINE
forward_grow(unsigned a, unsigned b, unsigned c, U v, unsigned e)
{
    return sink_full(a, b, c, 4, v, e);
}

/* The register argument D comes from a stack slot overwritten by
 * the new E, and the wide argument swaps with an adjacent scalar. */
static unsigned NOINLINE
forward_overlap(unsigned a, unsigned b, unsigned c, unsigned e,
                unsigned d, U v)
{
    return sink_full(a, b, c, d, v, e);
}

int main(void)
{
    U v = wide_input;
    unsigned e = input;
    fail_id = 1;
    if (forward_full(1,2,3,v,4,e) != 1) abort();
    fail_id = 2;
    if (forward_split(1,2,3,v,4,e) != 2) abort();
    fail_id = 3;
    if (forward_grow(1,2,3,v,e) != 3) abort();
    fail_id = 4;
    if (forward_overlap(1,2,3,e,4,v) != 4) abort();
    fail_id = 0;
    return 0;
}
