/* A cast is a scalar expression, even when its destination type
 * equals the declared type of the original bit-field.  Only the
 * uncast narrow field is subject to bit-field integer promotion.
 * The PDP-10 unsigned int remainder oracle uses 36 payload bits:
 * (2^36 - 13) % 61 == 45. */
struct fields {
    signed int s7 : 7;
    unsigned int u7 : 7;
    unsigned int u35 : 35;
    unsigned int u36 : 36;
    unsigned long ul7 : 7;
};

static volatile struct fields bits;
static volatile int dividend = -13;
volatile int fail_id;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    volatile struct fields *p = &bits;

    p->s7 = -13;
    p->u7 = 61;
    p->u35 = 0;
    p->u36 = 0;
    p->ul7 = 61;

    CHECK(1, dividend % p->u7 == -13);
    CHECK(2, p->s7 % p->u7 == -13);
    CHECK(3, dividend % (unsigned int)p->u7 == 45U);
    CHECK(4, p->s7 % (unsigned int)p->u7 == 45U);
    CHECK(5, (unsigned int)p->s7 % p->u7 == 45U);
    CHECK(6, dividend % (int)p->u7 == -13);
    CHECK(7, p->u35 - 2 < 0);
    CHECK(8, (unsigned int)p->u35 - 2 > 0);
    CHECK(9, p->u36 - 2 > 0);
    CHECK(10, (unsigned int)p->u36 - 2 > 0);
    CHECK(11, dividend % p->ul7 == -13);
    CHECK(12, dividend % (unsigned long)p->ul7 == 45UL);
    CHECK(13, (unsigned int)(p++)->u7 == 61U);
    CHECK(14, p == &bits + 1);

    fail_id = 0;
    return 0;
}
