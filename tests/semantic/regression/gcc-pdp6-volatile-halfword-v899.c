/* Unknown packed 9-bit pointer origins, native halfword access,
 * assignment results, and preservation of every neighboring byte.
 * The existing physical-request observer can use phase intervals.
 */
#define NI __attribute__((noinline))

struct record {
    short s;
    unsigned short u;
    unsigned char guard[3];
} __attribute__((packed));

volatile struct record watch_scalar[4];
volatile unsigned phase, fail_id, __test_exit, input_index, input_value;

static int NI put_s(volatile struct record *p, int v)
{
    return p->s = (short)v;
}

static unsigned NI put_u(volatile struct record *p, unsigned v)
{
    return p->u = (unsigned short)v;
}

static int NI get_s(volatile struct record *p)
{
    return p->s;
}

static unsigned NI get_u(volatile struct record *p)
{
    return p->u;
}

static int NI check_bytes(volatile unsigned char *p,
                          const unsigned char *expected)
{
    unsigned j;
    for (j = 0; j < 28; ++j)
        if (p[j] != expected[j])
            return 0;
    return 1;
}

int main(void)
{
    static const unsigned patterns[] = {
        0, 1, 0777, 01000, 0377777, 0400000, 0777777
    };
    volatile unsigned char *raw =
        (volatile unsigned char *)&watch_scalar[0];
    unsigned char expected[28];
    volatile struct record *p;
    unsigned i, j, k, v, pos, ur;
    int sv, sr;

    fail_id = 1;
    if (sizeof(struct record) != 7)
        return 1;
    for (k = 0; k < sizeof(patterns) / sizeof(patterns[0]); ++k) {
        for (i = 0; i < 4; ++i) {
            for (j = 0; j < 28; ++j)
                raw[j] = expected[j] = (j * 013U + 0654U) & 0777U;
            input_index = i;
            input_value = patterns[k];
            p = &watch_scalar[input_index];
            v = input_value;
            sv = (int)v;
            if (v & 0400000U)
                sv -= 01000000;
            pos = 7 * i;

            fail_id = 2;
            phase = 1;
            sr = put_s(p, sv);
            phase = 0;
            expected[pos] = v >> 9;
            expected[pos + 1] = v & 0777U;
            if (sr != sv || !check_bytes(raw, expected))
                return 2;

            fail_id = 3;
            phase = 1;
            sr = get_s(p);
            phase = 0;
            if (sr != sv)
                return 3;

            fail_id = 4;
            phase = 1;
            ur = put_u(p, v | 01000000U);
            phase = 0;
            expected[pos + 2] = v >> 9;
            expected[pos + 3] = v & 0777U;
            if (ur != v || !check_bytes(raw, expected))
                return 4;

            fail_id = 5;
            phase = 1;
            ur = get_u(p);
            phase = 0;
            if (ur != v)
                return 5;
        }
    }
    fail_id = 0;
    return 0;
}
