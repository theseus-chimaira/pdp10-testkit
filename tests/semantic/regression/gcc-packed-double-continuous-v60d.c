/* Continuous records start at arbitrary 9-bit positions.  Verify that
 * storing both physical D-format words leaves adjacent fields intact.
 */
struct record {
    unsigned char lead;
    double value[2];
    unsigned short tail;
} __attribute__((packed));
static struct record data[3];
static volatile unsigned index_value = 1;
static volatile double first = -1.5, second = 1.25;
volatile unsigned fail_id;

static double load(struct record *r, unsigned i) __attribute__((noinline));
static double load(struct record *r, unsigned i) { return r->value[i]; }
static double store(struct record *r, unsigned i, double v)
    __attribute__((noinline));
static double store(struct record *r, unsigned i, double v)
{ return (r->value[i] = v); }

int main(void)
{
    unsigned i = index_value, j, k;
    double a = first, b = second;
    fail_id = 1;
    for (j = 0; j < 3; ++j) {
        data[j].lead = 0123 + j;
        data[j].tail = 02345 + j;
        data[j].value[0] = a;
        data[j].value[i] = b;
    }
    for (j = 0; j < 3; ++j)
        if (data[j].value[0] != a || data[j].value[i] != b ||
            data[j].lead != 0123 + j || data[j].tail != 02345 + j)
            return 1;
    fail_id = 2;
    if (store(&data[i], i, a) != a || load(&data[i], i) != a)
        return 2;
    fail_id = 3;
    k = 0;
    if ((data[i].value[k++] = b) != b || k != 1 ||
        data[i].value[0] != b || data[i].value[i] != a) return 3;
    fail_id = 4;
    for (j = 0; j < 3; ++j) {
        if (data[j].lead != 0123 + j || data[j].tail != 02345 + j)
            return 4;
        if (j != i && (data[j].value[0] != a || data[j].value[i] != b))
            return 4;
    }
    fail_id = 0;
    return 0;
}

