/* Both integer ABIs use two physical words.  Conversion to wide
 * integer must happen before storing those words into a packed field.
 * Exercise named, local, indirect and memory-home parameter roots. */
__extension__ typedef long long wide_t;
__extension__ typedef unsigned long long uwide_t;
#define NI __attribute__((noinline))
volatile unsigned fail_id, selector;
static volatile long narrow_signed = -0777777L;
static volatile unsigned long narrow_unsigned = 0765432107654UL;
static volatile uwide_t source;
struct cell {
    unsigned before:9;
    uwide_t u;
    unsigned after:18;
} __attribute__((packed));
struct outer {
    unsigned head;
    struct cell a[4];
    unsigned tail;
};
union limbs { uwide_t u; unsigned long w[2]; };
static struct outer global;
static volatile struct cell named;
static struct cell sequence[4];

static int NI same(uwide_t a, uwide_t b)
{
    union limbs x,y;
    x.u=a; y.u=b;
    return a==b && x.w[0]==y.w[0] && x.w[1]==y.w[1];
}

static int NI parameter(struct outer p,unsigned i,uwide_t v)
{
    unsigned j;
    fail_id=10;
    if(!same((p.a[i].u=v),v))return 1;
    fail_id=11;
    if(p.head!=0123456701234U || p.tail!=0765432107654U)return 1;
    for(j=0;j<4;++j)
        if(p.a[j].before!=010+j || p.a[j].after!=020+j ||
           !same(p.a[j].u,j==i?v:0))return 1;
    return 0;
}

static int NI qualified(volatile struct outer p,unsigned i,uwide_t v)
{
    unsigned j;
    fail_id=12;
    if(!same((p.a[i].u=v),v))return 1;
    fail_id=13;
    for(j=0;j<4;++j)
        if(p.a[j].before!=010+j || p.a[j].after!=020+j ||
           !same(p.a[j].u,j==i?v:0))return 1;
    return 0;
}

static int NI roots(unsigned i,uwide_t v)
{
    struct cell local={011,v,0777776};
    struct cell *p=&local;
    fail_id=20;
    if(!same(local.u,v) || local.before!=011 || local.after!=0777776)return 1;
    named.before=012;named.after=0765432;
    fail_id=21;
    if(!same((named.u=narrow_signed),(uwide_t)narrow_signed) ||
       !same(named.u,(uwide_t)narrow_signed))return 1;
    fail_id=22;
    if(!same((named.u=narrow_unsigned),(uwide_t)narrow_unsigned) ||
       !same(named.u,(uwide_t)narrow_unsigned))return 1;
    if(named.before!=012 || named.after!=0765432)return 1;
    fail_id=23;
    sequence[i].before=013;sequence[i].after=0654321;
    if(!same((sequence[i].u=p->u),v) ||
       !same(sequence[i].u,v))return 1;
    if(sequence[i].before!=013 || sequence[i].after!=0654321)return 1;
    fail_id=24;
    if(!same((p->u=sequence[i].u),v) || !same(local.u,v))return 1;
    return 0;
}

int main(void)
{
    unsigned i,j;
    uwide_t v;
    global.head=0123456701234U;
    global.tail=0765432107654U;
    for(i=0;i<4;++i) {
        global.a[i].before=010+i;
        global.a[i].after=020+i;
        global.a[i].u=0;
    }
    source=~(uwide_t)0;
    for(i=0;i<4;++i) {
        selector=i;
        v=source-(uwide_t)i;
        if(parameter(global,selector,v) || qualified(global,selector,v)
           || roots(selector,v))return 1;
        fail_id=30;
        for(j=0;j<4;++j)
            if(global.a[j].before!=010+j || global.a[j].after!=020+j ||
               global.a[j].u!=0)return 1;
    }
    fail_id=0;
    return 0;
}
