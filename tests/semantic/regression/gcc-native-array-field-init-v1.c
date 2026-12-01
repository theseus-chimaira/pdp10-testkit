/* Static native scalar array fields must share the declared byte
 * coordinates with direct accesses and aggregate copies. */
struct payload {
    unsigned char a[5];
    short s[3];
    unsigned char b[4];
    int x;
};

struct payload records[2] = {
    { { 1, 2, 3, 4, 0405 }, { 11, -12, 13 }, { 6, 7, 8, 9 }, 012345 },
    { .a = { [4] = 0777 }, .s = { [1] = -0400 },
      .b = { [2] = 0401 }, .x = -17 }
};
struct payload copy;
volatile int index_value, fail_id;

static __attribute__((noinline)) int check(struct payload *p, int i)
{
    if (i == 0)
        return p->a[0] == 1 && p->a[3] == 4 && p->a[4] == 0405
            && p->s[0] == 11 && p->s[1] == -12 && p->s[2] == 13
            && p->b[0] == 6 && p->b[3] == 9 && p->x == 012345;
    return p->a[0] == 0 && p->a[3] == 0 && p->a[4] == 0777
        && p->s[0] == 0 && p->s[1] == -0400 && p->s[2] == 0
        && p->b[0] == 0 && p->b[1] == 0 && p->b[2] == 0401
        && p->b[3] == 0 && p->x == -17;
}

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    struct payload local;
    unsigned char *p;
    CHECK(1, sizeof(struct payload) == 20);
    CHECK(2, check(&records[0], 0) && check(&records[1], 1));
    index_value = 1;
    local = records[index_value];
    CHECK(3, check(&local, 1));
    copy = local;
    CHECK(4, check(&copy, 1));
    p = (unsigned char *)&records[0];
    CHECK(5, p[0] == 1 && p[4] == 0405 && p[5] == 0
             && p[6] == 0 && p[7] == 11 && p[12] == 6
             && p[15] == 9);
    CHECK(6, &records[0].s[0] == (short *)(p + 6));
    CHECK(7, check(&records[0], 0));
    fail_id = 0;
    return 0;
}
