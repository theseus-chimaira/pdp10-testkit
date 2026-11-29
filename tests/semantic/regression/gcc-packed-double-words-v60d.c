/* A D-format value occupies two physical 36-bit words.  An unaligned
 * field must preserve all 72 bits and both neighboring halfwords.
 */
struct record {
    unsigned short prefix __attribute__((packed, aligned(2)));
    double value[2] __attribute__((packed, aligned(2)));
    unsigned short suffix __attribute__((packed, aligned(2)));
};
union storage {
    struct record r;
    unsigned long raw[5];
};
union double_words {
    double d;
    unsigned long raw[2];
};
static union storage data[3];
static volatile unsigned index_value = 1;
static volatile double first = -1.5, second = 1.25;
volatile unsigned fail_id;

static int check(union storage *p, const union double_words *a,
                 const union double_words *b)
{
    const unsigned long mask = 0777777UL;
    return p->raw[0] == ((012345UL << 18) | (a->raw[0] >> 18))
        && p->raw[1] == (((a->raw[0] & mask) << 18) | (a->raw[1] >> 18))
        && p->raw[2] == (((a->raw[1] & mask) << 18) | (b->raw[0] >> 18))
        && p->raw[3] == (((b->raw[0] & mask) << 18) | (b->raw[1] >> 18))
        && p->raw[4] == (((b->raw[1] & mask) << 18) | 054321UL);
}

static double load(struct record *r, unsigned i) __attribute__((noinline));
static double load(struct record *r, unsigned i) { return r->value[i]; }
static double store(struct record *r, unsigned i, double v)
    __attribute__((noinline));
static double store(struct record *r, unsigned i, double v)
{ return (r->value[i] = v); }

int main(void)
{
    union storage local;
    union double_words a, b;
    unsigned i = index_value, j, k;
    a.d = first;
    b.d = second;
    fail_id = 1;
    if (sizeof(local) != 20) return 1;
    local.r.prefix = 012345;
    local.r.suffix = 054321;
    local.r.value[0] = a.d;
    local.r.value[i] = b.d;
    if (!check(&local, &a, &b)) return 1;
    fail_id = 2;
    if (local.r.value[0] != a.d || local.r.value[i] != b.d ||
        load(&local.r, i) != b.d) return 2;
    for (j = 0; j < 3; ++j) {
        data[j].r.prefix = 012345;
        data[j].r.suffix = 054321;
        data[j].r.value[0] = a.d;
        data[j].r.value[i] = b.d;
    }
    fail_id = 3;
    for (j = 0; j < 3; ++j)
        if (!check(&data[j], &a, &b) || data[j].r.value[i] != b.d)
            return 3;
    fail_id = 4;
    k = 0;
    if ((data[i].r.value[k++] = b.d) != b.d || k != 1 ||
        !check(&data[i], &b, &b)) return 4;
    fail_id = 5;
    if (store(&data[i].r, i, a.d) != a.d ||
        load(&data[i].r, i) != a.d || !check(&data[i], &b, &a) ||
        !check(&data[0], &a, &b) || !check(&data[2], &a, &b)) return 5;
    fail_id = 0;
    return 0;
}

