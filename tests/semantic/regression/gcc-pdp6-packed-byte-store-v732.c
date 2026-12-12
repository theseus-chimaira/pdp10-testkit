/* Exercise a full-word packed store at all four native byte positions.
 * Read the physical representation through volatile unsigned char lvalues,
 * independently of the full-word store lowering.  Retain assignment value,
 * source value, neighbor bytes and the separately volatile store path. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, selected, input;
struct record {
    unsigned char before;
    unsigned word;
    unsigned char after[2];
} __attribute__((packed));
static struct record a[4];

static unsigned NI put(struct record *p, unsigned value)
{
    struct record *volatile saved = p;
    unsigned r = (saved->word = value);
    if (r != value) return 0;
    return r ^ 0123456701234U;
}

static void NI vput(volatile struct record *p, unsigned value)
{
    volatile struct record *volatile saved = p;
    saved->word = value;
}

static int NI check(volatile unsigned char *p, unsigned which,
                    unsigned wanted, unsigned other)
{
    unsigned i, j, v;
    for (i = 0; i < 4; ++i) {
        v = i == which ? wanted : other;
        if (p[7*i] != 0100+i || p[7*i+5] != 0200+i ||
            p[7*i+6] != 0300+i) return 1;
        for (j = 0; j < 4; ++j)
            if (p[7*i+1+j] != ((v >> (9*(3-j))) & 0777U)) return 2;
    }
    return 0;
}

int main(void)
{
    static const unsigned values[] = {0, 1, 0777, 01000, 0777777,
        0400000000000U, 0123456701234U, 0765432107654U, 0777777777777U};
    volatile unsigned char *bytes = (volatile unsigned char *)a;
    unsigned i,j,k,t,old=0765432107654U;
    fail_id = 1;
    if (sizeof(struct record) != 7) return 1;
    for (k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k];
        for (i=0;i<4;++i) {
            selected=i;
            for(j=0;j<4;++j) {
                bytes[7*j]=0100+j;
                bytes[7*j+5]=0200+j;
                bytes[7*j+6]=0300+j;
                for(t=0;t<4;++t) bytes[7*j+1+t]=(old>>(9*(3-t)))&0777U;
            }
            fail_id=2;
            if(put(a+selected,input)!=(input^0123456701234U)) return 1;
            fail_id=3;
            if(check(bytes,i,input,old)) return 1;
            fail_id=4;
            vput(a+selected,~input);
            if(check(bytes,i,~input,old)) return 1;
        }
    }
    fail_id=0;
    return 0;
}
