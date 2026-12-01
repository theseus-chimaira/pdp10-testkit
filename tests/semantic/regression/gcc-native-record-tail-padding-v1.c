/* Ordinary records have word-rounded extents. A partial initializer
 * word already contains its tail padding; no extra word may follow.
 * Read with variable indices to compare emission and record stride. */
struct single { unsigned char a; };
struct pair { unsigned char a, b; };
struct triple { unsigned char a, b, c; };
struct mixed { unsigned char a; short b; };

struct single singles[3] = { { 1 }, { 2 }, { 3 } };
struct pair pairs[3] = { { 1, 2 }, { 3, 4 }, { 5, 6 } };
struct triple triples[3] = { { 7, 8, 9 }, { 10, 11, 12 }, { 13, 14, 15 } };
struct mixed mixed[3] = { { 16, -17 }, { 18, -19 }, { 20, -21 } };
struct triple sparse[4] = { [1] = { .c = 0777 }, [3] = { .b = 0401 } };
volatile int index_value;
volatile int fail_id;

#define CHECK(n, c) do { fail_id = (n); if (!(c)) return (n); } while (0)

int main(void)
{
    int i, j;

    for (i = 0; i < 3; ++i) {
        index_value = i;
        j = index_value;
        CHECK(1, singles[j].a == 1 + i);
        CHECK(2, pairs[j].a == 1 + 2*i && pairs[j].b == 2 + 2*i);
        CHECK(3, triples[j].a == 7 + 3*i && triples[j].b == 8 + 3*i &&
                 triples[j].c == 9 + 3*i);
        CHECK(4, mixed[j].a == 16 + 2*i && mixed[j].b == -17 - 2*i);
    }
    for (i = 0; i < 4; ++i) {
        index_value = i;
        j = index_value;
        CHECK(5, sparse[j].a == 0);
        CHECK(6, sparse[j].b == (i == 3 ? 0401 : 0));
        CHECK(7, sparse[j].c == (i == 1 ? 0777 : 0));
    }
    fail_id = 0;
    return 0;
}
