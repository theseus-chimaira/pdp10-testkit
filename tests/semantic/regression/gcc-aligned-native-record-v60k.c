/* Explicit field alignment must agree in layout, static initialization,
 * automatic storage, byte-pointer addresses and accesses. */
struct aligned_v60k {
    char a;
    char b __attribute__((aligned(2)));
    char c;
    char d __attribute__((aligned(4)));
};
static struct aligned_v60k rec_v60k = {'A', 'B', 'C', 'D'};
static struct aligned_v60k rows_v60k[2] = {
    {'1', '2', '3', '4'}, {'5', '6', '7', '8'}
};
static volatile struct aligned_v60k * volatile row_v60k = rows_v60k;
static struct aligned_v60k partial_v60k = {.d = 'Q'};
static char * volatile bp_v60k = &rec_v60k.b;
static char * volatile dp_v60k = &rec_v60k.d;
static char * volatile base_v60k = (char *)&rec_v60k;
volatile unsigned fail_id;

static int check_auto_v60k(void) __attribute__((noinline));
static int check_auto_v60k(void)
{
    struct aligned_v60k s;
    char * volatile b = &s.b;
    char * volatile d = &s.d;
    char * volatile base = (char *)&s;
    s.a = 'a';
    s.b = 'b';
    s.c = 'c';
    s.d = 'd';
    if (b - base != 2 || d - base != 4) return 1;
    if (*b != 'b' || *d != 'd') return 2;
    *b = 'x';
    *d = 'y';
    if (s.a != 'a' || s.b != 'x' || s.c != 'c' || s.d != 'y') return 3;
    return 0;
}

int main(void)
{
    fail_id = 1;
    if (sizeof(struct aligned_v60k) != 8) return 1;
    fail_id = 2;
    if (bp_v60k - base_v60k != 2 || dp_v60k - base_v60k != 4) return 2;
    fail_id = 3;
    if (*bp_v60k != 'B' || *dp_v60k != 'D') return 3;
    fail_id = 4;
    if (rec_v60k.a != 'A' || rec_v60k.b != 'B'
        || rec_v60k.c != 'C' || rec_v60k.d != 'D') return 4;
    fail_id = 5;
    *bp_v60k = 'X';
    *dp_v60k = 'Y';
    if (rec_v60k.a != 'A' || rec_v60k.b != 'X'
        || rec_v60k.c != 'C' || rec_v60k.d != 'Y') return 5;
    fail_id = 6;
    if (check_auto_v60k()) return 6;
    fail_id = 7;
    if (row_v60k[0].d != '4' || row_v60k[1].a != '5'
        || row_v60k[1].b != '6' || row_v60k[1].c != '7'
        || row_v60k[1].d != '8') return 7;
    fail_id = 8;
    if (partial_v60k.a || partial_v60k.b || partial_v60k.c
        || partial_v60k.d != 'Q') return 8;
    fail_id = 0;
    return 0;
}
