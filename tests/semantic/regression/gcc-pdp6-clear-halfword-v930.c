/* Native physical halfword clears: preserve every neighboring field
 * and record, including both edges of an unaligned 36-bit field. */
#define NI __attribute__((noinline))
struct record_v930 {
    unsigned left:18;
    unsigned word;
    unsigned right:18;
} __attribute__((packed));
volatile struct record_v930 watch_scalar[4];
volatile unsigned phase, selector, fail_id, __test_exit;

static void NI clear_left_v930(unsigned i) { watch_scalar[i].left=0; }
static void NI clear_word_v930(unsigned i) { watch_scalar[i].word=0; }
static void NI clear_right_v930(unsigned i) { watch_scalar[i].right=0; }

static int NI check_v930(unsigned i,unsigned cleared)
{
    unsigned j;
    for(j=0;j<4;++j) {
        if(watch_scalar[j].left != ((j==i && cleared>=1)?0:0777777U-j))
            return 1;
        if(watch_scalar[j].word != ((j==i && cleared>=2)?0:0765432101234U-j))
            return 2;
        if(watch_scalar[j].right != ((j==i && cleared>=3)?0:0400001U+j))
            return 3;
    }
    return 0;
}
int main(void)
{
    unsigned i,j;
    fail_id=1;
    if(sizeof(struct record_v930)!=8)return 1;
    for(i=0;i<4;++i) {
        for(j=0;j<4;++j) {
            watch_scalar[j].left=0777777U-j;
            watch_scalar[j].word=0765432101234U-j;
            watch_scalar[j].right=0400001U+j;
        }
        selector=i;
        fail_id=2;
        phase=1;clear_left_v930(selector);phase=0;
        if(check_v930(i,1))return 2;
        fail_id=3;
        phase=1;clear_word_v930(selector);phase=0;
        if(check_v930(i,2))return 3;
        fail_id=4;
        phase=1;clear_right_v930(selector);phase=0;
        if(check_v930(i,3))return 4;
    }
    fail_id=0;return 0;
}
