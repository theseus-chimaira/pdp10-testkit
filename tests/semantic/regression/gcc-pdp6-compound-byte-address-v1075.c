/* Native byte member compound assignments: address identity and one
   evaluation of each side effect, including nested and call operands. */
struct bytes_v1074 { unsigned char guard[2]; unsigned char a[13]; unsigned char tail; };
static struct bytes_v1074 data_v1074[3];
static volatile int base_calls_v1074, index_calls_v1074, value_calls_v1074;
volatile int fail_id, __test_exit;
static __attribute__((noinline)) struct bytes_v1074 *base_v1074(int n)
{
    ++base_calls_v1074;
    return &data_v1074[n];
}
static __attribute__((noinline)) int index_v1074(int i)
{
    ++index_calls_v1074;
    return i;
}
static __attribute__((noinline)) int value_v1074(int v)
{
    ++value_calls_v1074;
    return v;
}
static __attribute__((noinline)) unsigned int add_v1074(struct bytes_v1074 *p, int i, int d)
{
    unsigned char v = (p->a[i++] += d);
    return ((unsigned int)v << 5) | (unsigned int)i;
}
static __attribute__((noinline)) unsigned int calls_v1074(int n, int i, int d)
{
    return (base_v1074(n)->a[index_v1074(i)] ^= value_v1074(d));
}
static __attribute__((noinline)) unsigned int nested_v1074(struct bytes_v1074 *p, int i, int j)
{
    return (p->a[i] += (p->a[j] += 3));
}
static __attribute__((noinline)) unsigned int signed_index_v1074(struct bytes_v1074 *p, int i)
{
    /* Starting from the second record permits a negative record offset. */
    return (p[i].a[5] += 7);
}
int main(void)
{
    int n, i, j;
    unsigned int want;
    for (n = 0; n < 3; ++n) {
        data_v1074[n].guard[0] = 0123;
        data_v1074[n].guard[1] = 0456;
        data_v1074[n].tail = 0321;
        for (i = 0; i < 13; ++i) data_v1074[n].a[i] = 0770 + (i & 7);
        for (i = 0; i < 13; ++i) {
            want = ((0770 + (i & 7) + 10) & 0777);
            fail_id = 1;
            if (add_v1074(&data_v1074[n], i, 10) != ((want << 5) | (i + 1))) return 1;
            fail_id = 2;
            if (data_v1074[n].a[i] != want) return 2;
            base_calls_v1074 = index_calls_v1074 = value_calls_v1074 = 0;
            fail_id = 3;
            if (calls_v1074(n, i, 0512) != (want ^ 0512)) return 3;
            fail_id = 4;
            if (base_calls_v1074 != 1 || index_calls_v1074 != 1 || value_calls_v1074 != 1) return 4;
            fail_id = 5;
            if (data_v1074[n].a[i] != (want ^ 0512)) return 5;
        }
        fail_id = 6;
        if (data_v1074[n].guard[0] != 0123 || data_v1074[n].guard[1] != 0456 || data_v1074[n].tail != 0321) return 6;
    }
    for (i = 0; i < 13; ++i) for (j = 0; j < 13; ++j) if (i != j) {
        data_v1074[1].a[i] = 0776;
        data_v1074[1].a[j] = 0775;
        fail_id = 7;
        if (nested_v1074(&data_v1074[1], i, j) != 0776 || data_v1074[1].a[j] != 0 || data_v1074[1].a[i] != 0776) return 7;
    }
    fail_id = 8;
    data_v1074[0].a[5] = 0775;
    if (signed_index_v1074(&data_v1074[1], -1) != 4 || data_v1074[0].a[5] != 4) return 8;
    fail_id = 0;
    return 0;
}
