/* Returning diagnostic arms must rejoin the ordinary path. */
#define NI __attribute__((noinline))
volatile unsigned tag, total, calls;
static void NI note_event(void)
{
    total += tag;
    calls++;
}
static unsigned NI check_paths(unsigned a, unsigned b, unsigned c)
{
    if (a != 0) { tag = 1; note_event(); }
    if (b != 0) { tag = 2; note_event(); }
    if (c != 0) { tag = 4; note_event(); }
    return total;
}
/* Nonzero comparisons require a skip and JRST.  Exercise this
 * separate form too: it must not be treated as a direct JUMP. */
static unsigned NI check_compare(unsigned a, unsigned b, unsigned c)
{
    if (a != 3) { tag = 1; note_event(); }
    if (b != 5) { tag = 2; note_event(); }
    if (c != 7) { tag = 4; note_event(); }
    return total;
}
int main(void)
{
    unsigned i;
    for (i = 0; i != 8; ++i) {
        total = calls = 0;
        if (check_paths(i & 1, i & 2, i & 4) != i)
            return 1;
        if (calls != ((i & 1) != 0) + ((i & 2) != 0) + ((i & 4) != 0))
            return 2;
        total = calls = 0;
        if (check_compare((i & 1) ? 0 : 3, (i & 2) ? 0 : 5,
                          (i & 4) ? 0 : 7) != i)
            return 3;
        if (calls != ((i & 1) != 0) + ((i & 2) != 0) + ((i & 4) != 0))
            return 4;
    }
    return 0;
}
