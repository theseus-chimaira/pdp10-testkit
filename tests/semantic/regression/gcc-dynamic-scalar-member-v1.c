/* Native scalar member arrays must install their first element's byte
 * selector before applying a variable index.  Both halves of a word
 * and both pointer representations are covered. */
struct halves {
    int lead;
    unsigned char tag;
    short a[5];
    int tail;
};
struct bytes {
    unsigned char tag, guard;
    unsigned char a[9];
};

static struct halves h;
static struct bytes b;
volatile int index_value;
volatile int fail_id;

static __attribute__((noinline)) int hread(volatile struct halves *p, int i)
{
    return p->a[i];
}

static __attribute__((noinline)) int hwrite(struct halves *p, int i, int v)
{
    p->a[i++] = v;
    return i;
}

static __attribute__((noinline)) int hupdate(struct halves *p, int i, int d)
{
    short v = (p->a[i++] += d);
    return (int)v + i;
}

static __attribute__((noinline)) unsigned int bread(struct bytes *p, int i)
{
    return p->a[i];
}

static __attribute__((noinline)) int bwrite(volatile struct bytes *p, int i)
{
    p->a[i++] = 0777;
    return i;
}

/* Check the post-increment independently of the assignment value:
 * the caller must not depend on unspecified operand evaluation order. */
static __attribute__((noinline)) int bupdate(struct bytes *p, int i)
{
    unsigned char v = (p->a[i++] += 2);
    return (int)v * 16 + i;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    int i, j;
    h.lead = 123456;
    h.tag = 0401;
    h.tail = 654321;
    h.a[0] = -101; h.a[1] = -102; h.a[2] = -103;
    h.a[3] = -104; h.a[4] = -105;
    b.tag = 0402; b.guard = 0403;
    b.a[0] = 0200; b.a[1] = 0201; b.a[2] = 0202;
    b.a[3] = 0203; b.a[4] = 0204; b.a[5] = 0205;
    b.a[6] = 0206; b.a[7] = 0207; b.a[8] = 0210;
    for (i = 0; i < 5; ++i) {
        index_value = i;
        j = index_value;
        CHECK(1, hread(&h, j) == -101 - i);
        CHECK(2, hwrite(&h, j, -201-i) == i+1);
        CHECK(3, hread(&h, j) == -201-i);
    }
    for (i = 0; i < 9; ++i) {
        index_value = i;
        j = index_value;
        CHECK(4, bread(&b, j) == 0200+i);
    }
    index_value = 2;
    CHECK(5, hupdate(&h, index_value, 10) == -190);
    CHECK(6, h.a[0] == -201 && h.a[1] == -202 && h.a[2] == -193 &&
             h.a[3] == -204 && h.a[4] == -205);
    CHECK(7, h.lead == 123456 && h.tag == 0401 && h.tail == 654321);
    CHECK(8, bwrite(&b, index_value) == 3);
    CHECK(9, bupdate(&b, index_value) == 19);
    CHECK(10, b.tag == 0402 && b.guard == 0403 && b.a[2] == 1);
    for (i = 0; i < 9; ++i) {
        index_value = i;
        CHECK(11, bread(&b, index_value) == (i == 2 ? 1 : 0200+i));
    }
    fail_id = 0;
    return 0;
}
