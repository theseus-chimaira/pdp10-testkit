/* Named volatile and parameter-resident packed words. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input;

#define TEST(N, B) \
struct rec_##N { unsigned before:B; unsigned word; unsigned after:9; } \
    __attribute__((packed)); \
static volatile struct rec_##N g_##N; \
static void NI direct_##N(unsigned v) { g_##N.word=v; } \
static unsigned NI param_##N(struct rec_##N p, unsigned v) { \
    p.word=v; return p.word+(p.before!=0123)+(p.after!=0456); \
} \
static int NI check_##N(unsigned v) { \
    volatile struct rec_##N local; struct rec_##N arg; \
    g_##N.before=0123; g_##N.after=0456; g_##N.word=0; \
    fail_id=(N)*10+1; direct_##N(v); \
    if(g_##N.word!=v || g_##N.before!=0123 || g_##N.after!=0456)return 1; \
    fail_id=(N)*10+2; local.before=0123; local.after=0456; local.word=v; \
    if(local.word!=v || local.before!=0123 || local.after!=0456)return 1; \
    fail_id=(N)*10+3; arg.before=0123; arg.after=0456; arg.word=0; \
    if(param_##N(arg,v)!=v)return 1; \
    return 0; \
}
TEST(1,9)
TEST(2,18)
TEST(3,27)

int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,01000000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned i;
    for(i=0;i<sizeof(values)/sizeof(values[0]);++i) {
        input=values[i];
        if(check_1(input)||check_2(input)||check_3(input))return 1;
    }
    fail_id=0;return 0;
}
