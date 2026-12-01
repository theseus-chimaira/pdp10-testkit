/* Native record pointers can have a smaller byte size than the
 * record extent.  Indexing a member array must advance by the
 * full record, not one architectural byte. */
struct item {
    unsigned char c[4];
    unsigned char u;
    short s;
};
struct outer {
    int lead;
    struct item a[3];
    int tail;
};
static struct outer g;
volatile int index_value, fail_id;

static __attribute__((noinline)) struct item *address(struct outer *p, int i)
{
    return &p->a[i];
}

static __attribute__((noinline)) void fill(struct item *p, int n)
{
    p->c[0] = n;
    p->c[1] = n + 1;
    p->c[2] = n + 2;
    p->c[3] = n + 3;
    p->u = 0400 + n;
    p->s = -n;
}

static __attribute__((noinline)) int check(struct item *p, int n)
{
    return p->c[0] == n && p->c[1] == n + 1 && p->c[2] == n + 2
        && p->c[3] == n + 3 && p->u == 0400 + n && p->s == -n;
}

static __attribute__((noinline)) int update(struct outer *p, int i)
{
    struct item *q = &p->a[i++];
    q->s = -123;
    return i;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    struct outer local;
    int i;
    CHECK(1, sizeof(struct item) == 8);
    g.lead = 12345; g.tail = 54321;
    local.lead = 45678; local.tail = 87654;
    for (i = 0; i < 3; ++i) {
        index_value = i;
        fill(address(&g, index_value), 10 + i * 10);
        fill(address(&local, index_value), 40 + i * 10);
    }
    CHECK(2, check(&g.a[0], 10) && check(&g.a[1], 20) && check(&g.a[2], 30));
    CHECK(3, check(&local.a[0], 40) && check(&local.a[1], 50) && check(&local.a[2], 60));
    index_value = 1;
    CHECK(4, address(&g, index_value) == &g.a[1]);
    CHECK(5, address(&local, index_value) == &local.a[1]);
    CHECK(6, update(&g, index_value) == 2);
    CHECK(7, g.a[0].s == -10 && g.a[1].s == -123 && g.a[2].s == -30);
    CHECK(8, g.lead == 12345 && g.tail == 54321
             && local.lead == 45678 && local.tail == 87654);
    fail_id = 0;
    return 0;
}
