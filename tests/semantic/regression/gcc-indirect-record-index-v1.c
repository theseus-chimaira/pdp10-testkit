/* Indirect record-array references use the record stride, not the
 * selected scalar's byte size. Check address/load/store agreement and
 * a single evaluation of a side-effecting subscript. */
struct half_pair { short l; unsigned short r; };
struct halves { struct half_pair a[3]; };
struct byte_group { signed char a; unsigned char b; signed char c; unsigned char d; };
struct bytes { int guard; struct byte_group a[3]; int tail; };
struct mixed_pair { unsigned char c; short s; };
struct mixed { struct mixed_pair a[3]; };

static struct halves h = { { { -1, 0200001 }, { -2, 0200002 }, { -3, 0200003 } } };
static struct bytes b = { 123, { { -4, 0401, -7, 0411 },
                               { -5, 0402, -8, 0412 },
                               { -6, 0403, -9, 0413 } }, 456 };
static struct mixed m = { { { 0401, -17 }, { 0402, -19 }, { 0403, -21 } } };
volatile int index_value;
volatile int fail_id;

static __attribute__((noinline)) int half_read(volatile struct halves *p, int i)
{
    return p->a[i].l;
}

static __attribute__((noinline)) unsigned int half_right(struct halves *p, int i)
{
    return p->a[i].r;
}

static __attribute__((noinline)) int half_write(struct halves *p, int i)
{
    p->a[i++].r = 0377777;
    return i;
}

static __attribute__((noinline)) int byte_read(struct bytes *p, int i)
{
    return p->a[i].c;
}

static __attribute__((noinline)) int byte_write(volatile struct bytes *p, int i)
{
    p->a[i++].b = 0777;
    return i;
}

static __attribute__((noinline)) int mixed_read(struct mixed *p, int i)
{
    return p->a[i].s;
}

static __attribute__((noinline)) short *mixed_address(struct mixed *p, int i)
{
    return &p->a[i].s;
}

static __attribute__((noinline)) void mixed_write(struct mixed *p, int i)
{
    p->a[i].s = -37;
}

static __attribute__((noinline)) int constant_index(struct halves *p)
{
    return p->a[2].l;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    int i, j;
    for (i = 0; i < 3; ++i) {
        index_value = i;
        j = index_value;
        CHECK(1, half_read(&h, j) == -1 - i);
        CHECK(2, half_right(&h, j) == 0200001 + i);
        CHECK(3, byte_read(&b, j) == -7 - i);
    }
    index_value = 1;
    CHECK(4, half_write(&h, index_value) == 2);
    CHECK(5, h.a[0].r == 0200001 && h.a[1].r == 0377777 && h.a[2].r == 0200003);
    CHECK(6, h.a[0].l == -1 && h.a[1].l == -2 && h.a[2].l == -3);
    CHECK(7, byte_write(&b, index_value) == 2);
    CHECK(8, b.a[0].b == 0401 && b.a[1].b == 0777 && b.a[2].b == 0403);
    CHECK(9, b.a[1].a == -5 && b.a[1].c == -8 && b.a[1].d == 0412);
    CHECK(10, b.guard == 123 && b.tail == 456);
    CHECK(11, mixed_read(&m, index_value) == -19);
    CHECK(12, *mixed_address(&m, index_value) == -19);
    mixed_write(&m, index_value);
    CHECK(13, m.a[1].s == -37 && m.a[1].c == 0402);
    CHECK(14, m.a[0].s == -17 && m.a[2].s == -21);
    CHECK(15, constant_index(&h) == -3);
    fail_id = 0;
    return 0;
}
