/* Word-sized packed records can still contain unaligned word fields.
 * Exercise their actual byte positions, including a nonzero incoming
 * P/S selector, volatile stores and both physical-word crossings. */
struct mixed {
    short a;
    long b;
    short c;
    short d;
    struct { unsigned char x[6]; } __attribute__((packed)) e;
} __attribute__((packed));

struct wrapper {
    unsigned char lead;
    struct mixed value;
    unsigned char tail;
} __attribute__((packed));

static struct wrapper g;
volatile int input_value, fail_id;

static __attribute__((noinline)) void fill(volatile struct mixed *p, int v)
{
    p->a = -v;
    p->b = 012345670123L;
    p->c = -012345;
    p->d = 0177777;
    p->e.x[0] = 0400 + v;
    p->e.x[5] = 0777;
}

static __attribute__((noinline)) int check(volatile struct mixed *p, int v)
{
    return p->a == -v && p->b == 012345670123L
        && p->c == -012345 && p->d == 0177777
        && p->e.x[0] == 0400 + v && p->e.x[5] == 0777;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    struct mixed local = { -17, 012345670123L, -012345, 0177777,
                            { { 0421, 0, 0, 0, 0, 0777 } } };
    volatile struct mixed *p = &g.value;
    unsigned char *raw = (unsigned char *)&g;
    input_value = 17;
    g.lead = 0123; g.tail = 0456;
    CHECK(1, sizeof(struct mixed) == 16 && sizeof(struct wrapper) == 18);
    CHECK(2, check(&local, input_value));
    fill(p, input_value);
    CHECK(3, check(p, input_value));
    CHECK(4, g.lead == 0123 && g.tail == 0456);
    CHECK(5, raw[0] == 0123 && raw[1] == 0777 && raw[2] == 0757
             && raw[3] == 012 && raw[4] == 0345 && raw[5] == 0670
             && raw[6] == 0123 && raw[7] == 0765 && raw[8] == 0433
             && raw[9] == 0177 && raw[10] == 0777 && raw[11] == 0421
             && raw[16] == 0777 && raw[17] == 0456);
    CHECK(6, (p->a = -23) == -23);
    CHECK(7, p->a == -23 && p->b == 012345670123L && p->c == -012345);
    CHECK(8, g.lead == 0123 && g.tail == 0456);
    fail_id = 0;
    return 0;
}
