/* Narrow scalar stack stores need not clear unused word bits.  Check
 * argument copies and loads with deliberately reused stack storage. */
extern void abort(void);
volatile unsigned fail_id;
static volatile unsigned long seed_v60l = 0777777777777UL;
static volatile unsigned char byte_v60l = 0377;
static volatile unsigned short half_v60l = 0123456;

struct args_v60l { unsigned long w[5]; };
struct result_v60l { unsigned long w[5]; };
static struct args_v60l args_v60l = {{1, 2, 3, 4, 5}};

static void poison_v60l(void) __attribute__((noinline));
static void poison_v60l(void)
{
    volatile unsigned long w[48];
    unsigned int i;
    for (i = 0; i < 48; ++i) w[i] = seed_v60l;
}

static struct result_v60l copy_v60l(struct args_v60l a,
    unsigned char b, unsigned short h, struct args_v60l z)
    __attribute__((noinline));
static struct result_v60l copy_v60l(struct args_v60l a,
    unsigned char b, unsigned short h, struct args_v60l z)
{
    struct result_v60l r;
    volatile unsigned char *bp = &b;
    volatile unsigned short *hp = &h;
    r.w[0] = b;
    r.w[1] = h;
    *bp = 0401;
    *hp = 0400001;
    r.w[2] = b;
    r.w[3] = h;
    r.w[4] = a.w[0] + z.w[4];
    return r;
}

int main(void)
{
    struct result_v60l r;
    poison_v60l();
    r = copy_v60l(args_v60l, byte_v60l, half_v60l, args_v60l);
    fail_id = 1;
    if (r.w[0] != 0377) abort();
    fail_id = 2;
    if (r.w[1] != 0123456) abort();
    fail_id = 3;
    if (r.w[2] != 0401) abort();
    fail_id = 4;
    if (r.w[3] != 0400001) abort();
    fail_id = 5;
    if (r.w[4] != 6) abort();
    fail_id = 0;
    return 0;
}
