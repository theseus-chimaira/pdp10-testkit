/* Exercise unaligned full-word stores through stack-held record pointers.
 * The neighboring fields and the unselected array element must survive. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, selector;

#define TEST(N, B) \
struct rec_##N { unsigned before : B; unsigned word; unsigned after : 9; } \
    __attribute__((packed)); \
static struct rec_##N global_##N[2]; \
static void NI write_##N(struct rec_##N *p, unsigned value) \
{ \
    struct rec_##N *volatile saved = p; \
    saved->word = value; \
} \
static void NI vwrite_##N(volatile struct rec_##N *p, unsigned value) \
{ \
    volatile struct rec_##N *volatile saved = p; \
    saved->word = value; \
} \
static unsigned NI read_##N(volatile struct rec_##N *p) \
{ \
    volatile struct rec_##N *volatile saved = p; \
    return saved->word; \
} \
static int NI check_##N(unsigned value, unsigned i) \
{ \
    struct rec_##N *p = global_##N; \
    p[0].before = 0123; p[1].before = 0456; \
    p[0].after = 0765; p[1].after = 0321; \
    p[0].word = 0123456701234U; p[1].word = 0765432107654U; \
    fail_id = (N)*10+1; \
    write_##N(p+i, value); \
    if (read_##N(p+i) != value || \
        p[1-i].word != (i ? 0123456701234U : 0765432107654U)) return 1; \
    fail_id = (N)*10+2; \
    vwrite_##N(p+i, ~value); \
    if (read_##N(p+i) != ~value || \
        p[1-i].word != (i ? 0123456701234U : 0765432107654U)) return 1; \
    fail_id = (N)*10+3; \
    if (p[0].before != 0123 || p[1].before != 0456 || \
        p[0].after != 0765 || p[1].after != 0321) return 1; \
    return 0; \
}

TEST(1,9)
TEST(2,18)
TEST(3,27)

int main(void)
{
    static const unsigned values[] = {0, 1, 0777, 01000, 0777777,
        01000000, 0123456701234U, 0400000000000U, 0777777777777U};
    unsigned i,j;
    for (i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];
        for (j=0;j<2;++j) {
            selector=j;
            if (check_1(input,selector) || check_2(input,selector) ||
                check_3(input,selector)) return 1;
        }
    }
    fail_id=0;
    return 0;
}
