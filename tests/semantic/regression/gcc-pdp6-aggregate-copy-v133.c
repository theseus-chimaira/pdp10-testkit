/* Two physical 36-bit words are not a native71 arithmetic pair.
   Preserve independent high bits, adjacent objects and exact self-copy. */
typedef unsigned long W;
struct pair { W a,b; };
struct guarded { W before; struct pair p; W after; };
static volatile struct guarded source = {0123,{0400000000001UL,0377777777776UL},0456};
static volatile struct guarded dest = {0765,{0,0},0432};
volatile unsigned fail_id;

static __attribute__((noinline)) void copy(volatile struct pair *d,
                                          const volatile struct pair *s)
{
    *d = *s;
}

int main(void)
{
    struct pair tmp;
    fail_id = 1;
    copy(&dest.p,&source.p);
    if (dest.p.a != 0400000000001UL || dest.p.b != 0377777777776UL) return 1;
    fail_id = 2;
    copy(&dest.p,&dest.p);
    if (dest.p.a != 0400000000001UL || dest.p.b != 0377777777776UL) return 1;
    fail_id = 3;
    tmp = source.p;
    tmp.a ^= 0777777777777UL;
    dest.p = tmp;
    if (dest.p.a != 0377777777776UL || dest.p.b != 0377777777776UL) return 1;
    fail_id = 4;
    if (source.p.a != 0400000000001UL || source.p.b != 0377777777776UL) return 1;
    if (source.before != 0123 || source.after != 0456 ||
        dest.before != 0765 || dest.after != 0432) return 1;
    fail_id = 0;
    return 0;
}
