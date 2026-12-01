/* Record stride and member element stride are independent coordinates.
 * Use constant-index initialization as an independent reference. */
struct item { unsigned char op, ix; char data[9]; };
struct half_item { int tag; short data[3]; int tail; };
struct container { struct item items[3]; };
static struct item global_items[3];
static struct half_item halves[3];
static struct container nested;
volatile int row_index, column_index, fail_id;

static __attribute__((noinline)) char *address(int i, int j)
{
    return &global_items[i].data[j];
}
static __attribute__((noinline)) int read_at(int i, int j)
{
    return global_items[i].data[j];
}
static __attribute__((noinline)) int write_at(int i, int j)
{
    global_items[i++].data[j++] = 0777;
    return i * 16 + j;
}
static __attribute__((noinline)) int half_update(int i, int j)
{
    short v = (halves[i++].data[j++] -= 3);
    return v + i * 16 + j;
}
static __attribute__((noinline)) int local_check(int i, int j)
{
    struct item a[2];
    a[0].data[3] = 13;
    a[1].data[3] = 23;
    a[i].data[j] += 5;
    return a[0].data[3] == 13 && a[1].data[3] == 28
        && &a[i].data[j] == &a[1].data[3];
}
static __attribute__((noinline)) int nested_check(volatile struct container *p,
                                               int i, int j)
{
    p->items[i].data[j] = 42;
    return p->items[i].data[j];
}
#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)
int main(void)
{
    int i, j;
    global_items[0].data[3] = 13;
    global_items[1].data[3] = 23;
    row_index = 1; column_index = 3;
    CHECK(1, address(row_index, column_index) == &global_items[1].data[3]);
    CHECK(2, read_at(row_index, column_index) == 23);
    for (i = 0; i < 3; ++i)
        for (j = 0; j < 9; ++j)
            global_items[i].data[j] = 32 * i + j;
    for (i = 0; i < 3; ++i)
        for (j = 0; j < 9; ++j)
            CHECK(3, read_at(i, j) == 32 * i + j);
    CHECK(4, write_at(row_index, column_index) == 36);
    CHECK(5, global_items[0].data[3] == 3 && global_items[1].data[3] == 0777
             && global_items[2].data[3] == 67);
    halves[0].data[1] = -12; halves[1].data[1] = -22;
    halves[2].data[1] = -32; halves[1].tag = 123; halves[1].tail = 456;
    column_index = 1;
    CHECK(6, half_update(row_index, column_index) == 9);
    CHECK(7, halves[0].data[1] == -12 && halves[1].data[1] == -25
             && halves[2].data[1] == -32);
    CHECK(8, halves[1].tag == 123 && halves[1].tail == 456);
    column_index = 3;
    CHECK(9, local_check(row_index, column_index));
    CHECK(10, nested_check(&nested, row_index, column_index) == 42);
    CHECK(11, nested.items[0].data[3] == 0 && nested.items[1].data[3] == 42
              && nested.items[2].data[3] == 0);
    fail_id = 0;
    return 0;
}
