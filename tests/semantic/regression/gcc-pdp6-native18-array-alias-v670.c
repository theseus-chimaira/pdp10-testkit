/* Native halfword array accesses must preserve the neighboring half,
 * evaluate the index once, and agree with the escaped typed pointer.
 * Include signed and unsigned values, odd extents and volatile stores.
 */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
volatile unsigned __test_exit;
static volatile unsigned selected;
static short values[7];
static volatile unsigned short vvalues[7];

static short NI signed_case(unsigned i, short x)
{
    short *p = &values[i];
    short y = (values[i++] = x);
    if (i != selected + 1 || *p != x || y != x)
        return 1;
    *p = -1;
    if (values[selected] != -1)
        return 2;
    return 0;
}

static int NI unsigned_case(unsigned i, unsigned x)
{
    volatile unsigned short *p = &vvalues[i];
    unsigned y = (vvalues[i++] = x);
    if (i != selected + 1 || *p != (x & 0777777U)
        || y != (x & 0777777U))
        return 1;
    *p = 0400000U;
    if (vvalues[selected] != 0400000U)
        return 2;
    return 0;
}

static int NI stack_case(unsigned i)
{
    short a[7];
    short *p;
    unsigned j;
    for (j = 0; j < 7; ++j)
        a[j] = j + 1;
    p = &a[i];
    a[i] = -131072;
    if (*p != -131072)
        return 1;
    *p = 131071;
    for (j = 0; j < 7; ++j)
        if (a[j] != (j == i ? 131071 : (int)j + 1))
            return 2;
    return 0;
}

int main(void)
{
    unsigned i, j;
    for (i = 0; i < 7; ++i) {
        selected = i;
        for (j = 0; j < 7; ++j) {
            values[j] = j + 1;
            vvalues[j] = j + 1;
        }
        fail_id = 1;
        if (signed_case(selected, -131072)) return 1;
        fail_id = 2;
        if (unsigned_case(selected, 0123456701234U)) return 2;
        fail_id = 3;
        if (stack_case(selected)) return 3;
        fail_id = 4;
        for (j = 0; j < 7; ++j) {
            if (values[j] != (j == i ? -1 : (int)j + 1)) return 4;
            if (vvalues[j] != (j == i ? 0400000U : j + 1)) return 4;
        }
    }
    fail_id = 0;
    return 0;
}
