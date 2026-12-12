/* A four-byte packed record can be embedded at any byte position.
   Access it through a real pointer, not just a constant field path. */
#include "pdp10-types.h"
#include "test-compiler-compat.h"

typedef pdp10_uint16_t u16;
struct inner {
    unsigned char a;
    u16 b;
    unsigned char c;
} PDP10_PACKED;
struct outer {
    unsigned char tag;
    struct inner v;
    unsigned char tail[2];
} PDP10_PACKED;

static struct outer x[4];
static struct inner * volatile selected;

static PDP10_NOINLINE int change(struct inner *p, unsigned int n)
{
    p->a = n;
    p->b = (u16)(0100000U + n);
    p->c = n + 1;
    if (p->a != n || p->b != 0100000U + n || p->c != n + 1)
        return 1;
    p->b += 7;
    if (p->b != 0100007U + n)
        return 2;
    return 0;
}

/* The original change() body above is unchanged.  Exercise all
   starting slots and values on both sides of the narrowing bounds. */
int fail_id;
static volatile unsigned int input_v1261;
static volatile unsigned int result_v1261;

#define CMP_V1261(NAME, TYPE, COND) \
static PDP10_NOINLINE unsigned int NAME(unsigned int a, unsigned int b) \
{ \
    TYPE t = (TYPE)a; \
    if (COND) result_v1261 = 11; \
    else result_v1261 = 23; \
    return result_v1261; \
}
CMP_V1261(eq9_v1261, unsigned char, t == a)
CMP_V1261(ne9_v1261, unsigned char, t != a)
CMP_V1261(eq16_v1261, u16, t == a)
CMP_V1261(ne16_v1261, u16, t != a)
CMP_V1261(other9_v1261, unsigned char, t == b)
CMP_V1261(other16_v1261, u16, t != b)
CMP_V1261(signed9_v1261, signed char, (unsigned int)t == a)
CMP_V1261(changed9_v1261, unsigned char, t == a + b)

struct row_v1261 {
    unsigned int n, a, b, c, status;
};
static const struct row_v1261 rows_v1261[] = {
    {00U, 00U, 0100007U, 01U, 00U},
    {01U, 01U, 0100010U, 02U, 00U},
    {02U, 02U, 0100011U, 03U, 00U},
    {03U, 03U, 0100012U, 04U, 00U},
    {04U, 04U, 0100013U, 05U, 00U},
    {07U, 07U, 0100016U, 010U, 00U},
    {010U, 010U, 0100017U, 011U, 00U},
    {017U, 017U, 0100026U, 020U, 00U},
    {020U, 020U, 0100027U, 021U, 00U},
    {037U, 037U, 0100046U, 040U, 00U},
    {040U, 040U, 0100047U, 041U, 00U},
    {077U, 077U, 0100106U, 0100U, 00U},
    {0100U, 0100U, 0100107U, 0101U, 00U},
    {0177U, 0177U, 0100206U, 0200U, 00U},
    {0200U, 0200U, 0100207U, 0201U, 00U},
    {0376U, 0376U, 0100405U, 0377U, 00U},
    {0377U, 0377U, 0100406U, 0400U, 00U},
    {0400U, 0400U, 0100407U, 0401U, 00U},
    {0401U, 0401U, 0100410U, 0402U, 00U},
    {0776U, 0776U, 0101005U, 0777U, 00U},
    {0777U, 0777U, 0100777U, 00U, 01U},
    {01000U, 00U, 0101000U, 01U, 01U},
    {01001U, 01U, 0101001U, 02U, 01U},
    {01777U, 0777U, 0101777U, 00U, 01U},
    {02000U, 00U, 0102000U, 01U, 01U},
    {03777U, 0777U, 0103777U, 00U, 01U},
    {04000U, 00U, 0104000U, 01U, 01U},
    {07777U, 0777U, 0107777U, 00U, 01U},
    {010000U, 00U, 0110000U, 01U, 01U},
    {017777U, 0777U, 0117777U, 00U, 01U},
    {020000U, 00U, 0120000U, 01U, 01U},
    {037777U, 0777U, 0137777U, 00U, 01U},
    {040000U, 00U, 0140000U, 01U, 01U},
    {077776U, 0776U, 0177776U, 0777U, 01U},
    {077777U, 0777U, 0177777U, 00U, 01U},
    {0100000U, 00U, 00U, 01U, 01U},
    {0100001U, 01U, 01U, 02U, 01U},
    {0177776U, 0776U, 077776U, 0777U, 01U},
    {0177777U, 0777U, 077777U, 00U, 01U},
    {0200000U, 00U, 0100000U, 01U, 01U},
    {0200001U, 01U, 0100001U, 02U, 01U},
    {0377777U, 0777U, 077777U, 00U, 01U},
    {0400000U, 00U, 0100000U, 01U, 01U},
    {0777777U, 0777U, 077777U, 00U, 01U},
    {01000000U, 00U, 0100000U, 01U, 01U},
    {01777777U, 0777U, 077777U, 00U, 01U},
    {02000000U, 00U, 0100000U, 01U, 01U},
    {03777777U, 0777U, 077777U, 00U, 01U},
    {04000000U, 00U, 0100000U, 01U, 01U},
    {07777777U, 0777U, 077777U, 00U, 01U},
    {010000000U, 00U, 0100000U, 01U, 01U},
    {017777777U, 0777U, 077777U, 00U, 01U},
    {020000000U, 00U, 0100000U, 01U, 01U},
    {037777777U, 0777U, 077777U, 00U, 01U},
    {040000000U, 00U, 0100000U, 01U, 01U},
    {077777777U, 0777U, 077777U, 00U, 01U},
    {0100000000U, 00U, 0100000U, 01U, 01U},
    {0177777777U, 0777U, 077777U, 00U, 01U},
    {0200000000U, 00U, 0100000U, 01U, 01U},
    {0377777777U, 0777U, 077777U, 00U, 01U},
    {0400000000U, 00U, 0100000U, 01U, 01U},
    {0777777777U, 0777U, 077777U, 00U, 01U},
    {01000000000U, 00U, 0100000U, 01U, 01U},
    {01777777777U, 0777U, 077777U, 00U, 01U},
    {02000000000U, 00U, 0100000U, 01U, 01U},
    {03777777777U, 0777U, 077777U, 00U, 01U},
    {04000000000U, 00U, 0100000U, 01U, 01U},
    {07777777777U, 0777U, 077777U, 00U, 01U},
    {010000000000U, 00U, 0100000U, 01U, 01U},
    {017777777777U, 0777U, 077777U, 00U, 01U},
    {020000000000U, 00U, 0100000U, 01U, 01U},
    {037777777777U, 0777U, 077777U, 00U, 01U},
    {040000000000U, 00U, 0100000U, 01U, 01U},
    {077777777777U, 0777U, 077777U, 00U, 01U},
    {0100000000000U, 00U, 0100000U, 01U, 01U},
    {0177777777777U, 0777U, 077777U, 00U, 01U},
    {0200000000000U, 00U, 0100000U, 01U, 01U},
    {0377777777777U, 0777U, 077777U, 00U, 01U},
    {0400000000000U, 00U, 0100000U, 01U, 01U},
    {0400000000001U, 01U, 0100001U, 02U, 01U},
    {0777777777776U, 0776U, 077776U, 0777U, 01U},
    {0777777777777U, 0777U, 077777U, 00U, 01U},
};
int main(void)
{
    unsigned int i, j, n, k;
    int r;
    const struct row_v1261 *v;
    for (i = 0; i < sizeof(rows_v1261)/sizeof(rows_v1261[0]); ++i) {
        v = &rows_v1261[i];
        input_v1261 = v->n;
        n = input_v1261;
        for (j = 0; j < 4; ++j) {
            fail_id = 1 + 4*i + j;
            x[j].tag = 0123;
            x[j].tail[0] = 0456;
            x[j].tail[1] = 0670;
            selected = &x[j].v;
            r = change(selected, n);
            if ((unsigned int)r != v->status || x[j].v.a != v->a ||
                x[j].v.b != v->b || x[j].v.c != v->c ||
                x[j].tag != 0123 || x[j].tail[0] != 0456 ||
                x[j].tail[1] != 0670) return 1;
        }
        fail_id = 1000 + i;
        if (eq9_v1261(n, 0) != (n == v->a ? 11U : 23U) ||
            ne9_v1261(n, 0) != (n == v->a ? 23U : 11U) ||
            eq16_v1261(n, 0) != (n < 0200000U ? 11U : 23U) ||
            ne16_v1261(n, 0) != (n < 0200000U ? 23U : 11U)) return 2;
        k = n & 0177777U;
        if (other9_v1261(n, v->a) != 11 ||
            other9_v1261(n, v->a ^ 1U) != 23 ||
            other16_v1261(n, k) != 23 ||
            other16_v1261(n, k ^ 1U) != 11) return 3;
        k = v->a;
        if (k & 0400U) k |= ~0777U;
        if (signed9_v1261(n, 0) != (n == k ? 11U : 23U) ||
            changed9_v1261(n, v->a - n) != 11 ||
            changed9_v1261(n, (v->a ^ 1U) - n) != 23) return 4;
    }
    fail_id = 0;
    return 0;
}
