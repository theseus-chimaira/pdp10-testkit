/* A complete word-aligned aggregate must retain all physical bits,
 * rather than becoming a normalized 71-bit arithmetic value. */
extern void abort(void);
volatile unsigned fail_id;
struct inner { unsigned char a[3]; short s; unsigned char b[2]; };
struct outer { unsigned long pad[8]; struct inner in[2]; unsigned long tail; };
static struct outer src, dst;
static volatile unsigned seed = 0777U;
static void fill(struct inner *p, unsigned v)
{
    p->a[0] = v; p->a[1] = v-1; p->a[2] = v-2;
    p->s = -12345; p->b[0] = v-3; p->b[1] = v-4;
}
static void check(const struct inner *p, unsigned v)
{
    if (p->a[0] != v || p->a[1] != v-1 || p->a[2] != v-2 ||
        p->s != -12345 || p->b[0] != v-3 || p->b[1] != v-4)
        abort();
}
static void transfer(struct outer *d, const struct outer *s)
    __attribute__((noinline));
static void transfer(struct outer *d, const struct outer *s)
{
    d->in[1] = s->in[0];
}
int main(void)
{
    struct outer local;
    unsigned v = seed;
    fill(&src.in[0],v); fill(&src.in[1],v-10);
    fill(&dst.in[0],v-20); dst.pad[2]=0123456701234UL;
    dst.tail=0765432107654UL;
    fail_id=1;
    dst.in[1]=src.in[0];
    check(&dst.in[1],v); check(&dst.in[0],v-20);
    if (dst.pad[2]!=0123456701234UL || dst.tail!=0765432107654UL) abort();
    fail_id=2;
    local.in[0]=src.in[1]; check(&local.in[0],v-10);
    fail_id=3;
    local.in[1]=local.in[0]; check(&local.in[1],v-10);
    fail_id=4;
    transfer(&dst,&local); check(&dst.in[1],v-10);
    fail_id=5;
    src.in[0]=dst.in[1]; check(&src.in[0],v-10);
    fail_id=0;
    return 0;
}
