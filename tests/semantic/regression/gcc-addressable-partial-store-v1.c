/* Partial stores into addressable two-word aggregates must survive
 * ADDRESSOF elimination and preserve all other initialized bits. */
struct mixed {
    signed char a;
    unsigned char b;
    short h;
    int w;
};
volatile int input_value, fail_id;

static __attribute__((noinline)) void copy(struct mixed *d, const struct mixed *s)
{
    *d = *s;
}

static __attribute__((noinline)) int check(const struct mixed *p, int a,
                                         int b, int h, int w)
{
    return p->a == a && p->b == b && p->h == h && p->w == w;
}

static __attribute__((noinline)) void change(struct mixed *p)
{
    p->a = -19;
    p->h = -1234;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    struct mixed a, b, c;
    int v;
    input_value = 17;
    v = input_value;
    a.a = -v;
    a.b = 0400 + v;
    a.h = -012345;
    a.w = 0123456;
    b.a = 0; b.b = 0; b.h = 0; b.w = 0;
    copy(&b, &a);
    CHECK(1, check(&b, -17, 0421, -012345, 0123456));
    a.b = 0777;
    a.h += 5;
    CHECK(2, check(&a, -17, 0777, -012340, 0123456));
    CHECK(3, check(&b, -17, 0421, -012345, 0123456));
    change(&a);
    c = a;
    CHECK(4, check(&c, -19, 0777, -1234, 0123456));
    c.a = 0377;
    c.b = 0;
    CHECK(5, check(&c, 0377, 0, -1234, 0123456));
    CHECK(6, check(&a, -19, 0777, -1234, 0123456));
    fail_id = 0;
    return 0;
}
