/* Word-origin arrays with both even and odd packed byte strides.
 * Check signed loads, crossing stores, side effects and neighboring
 * fields via the independent architectural byte representation. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, vi, vj, input;
struct even_cell {
    unsigned before:7;
    int s:9;
    unsigned u:16;
    unsigned h:18;
    unsigned after:4;
} __attribute__((packed));
struct odd_cell {
    unsigned before:7;
    int s:9;
    unsigned u:16;
    unsigned h:18;
    unsigned after:13;
} __attribute__((packed));
struct even_outer { unsigned head; struct even_cell a[4]; unsigned tail; };
struct odd_outer { unsigned head; struct odd_cell a[4]; unsigned tail; };
static volatile struct even_outer eg[2];
static struct odd_outer og[2];

/* Bits are numbered from the high bit of the first native byte. */
static unsigned NI field(volatile unsigned char *p, unsigned pos, unsigned len)
{
    unsigned r=0, i;
    for(i=0;i<len;++i,++pos)
        r=(r<<1)|((p[pos/9]>>(8-pos%9))&1);
    return r;
}

#define EXERCISE(g, stride, amask) do { \
    unsigned i,j,x,y,v,k; int sv; \
    volatile unsigned char *p; \
    if(sizeof((g)[0].a[0])!=(stride)) return 1; \
    for(k=0;k<4;++k) { \
        input=patterns[k]; v=input; \
        sv=(int)(v&0777); if(sv&0400) sv-=01000; \
        for(x=0;x<2;++x) { \
            (g)[x].head=0123456701234U+x; \
            (g)[x].tail=0765432107654U-x; \
            for(y=0;y<4;++y) { \
                (g)[x].a[y].before=010+x*4+y; \
                (g)[x].a[y].s=-1; \
                (g)[x].a[y].u=012345; \
                (g)[x].a[y].h=0654321; \
                (g)[x].a[y].after=(3+x*4+y)&(amask); \
            } \
        } \
        for(x=0;x<2;++x)for(y=0;y<4;++y) { \
            vi=x; vj=y; i=vi; j=vj; \
            if(((g)[i++].a[j++].u=v)!=(v&0177777) || i!=x+1 || j!=y+1) return 2; \
            if(((g)[vi].a[vj].s=(int)v)!=sv || (g)[vi].a[vj].s!=sv) return 3; \
            if(((g)[vi].a[vj].h=v)!=(v&0777777) || (g)[vi].a[vj].h!=(v&0777777)) return 4; \
            if((g)[vi].a[vj].u!=(v&0177777)) return 5; \
        } \
        for(x=0;x<2;++x) { \
            if((g)[x].head!=0123456701234U+x || (g)[x].tail!=0765432107654U-x) return 6; \
            p=(volatile unsigned char *)&(g)[x].a[0]; \
            for(y=0;y<4;++y,p+=(stride)) { \
                if(field(p,0,7)!=010+x*4+y || field(p,7,9)!=(v&0777) || \
                   field(p,16,16)!=(v&0177777) || field(p,32,18)!=(v&0777777) || \
                   field(p,50,(stride)*9-50)!=((3+x*4+y)&(amask))) return 7; \
            } \
        } \
    } \
} while(0)

static const unsigned patterns[]={0,0400,0123456701234U,0777777777777U};
static int NI even_global(void) { EXERCISE(eg,6,017); return 0; }
static int NI odd_global(void) { EXERCISE(og,7,017777); return 0; }
static int NI even_local(void) {
    struct even_outer a[2]; EXERCISE(a,6,017); return 0;
}
static int NI odd_local(void) {
    volatile struct odd_outer a[2]; EXERCISE(a,7,017777); return 0;
}
int main(void)
{
    unsigned r;
    fail_id=010; r=even_global(); if(r){fail_id+=r;return 1;}
    fail_id=020; r=odd_global(); if(r){fail_id+=r;return 1;}
    fail_id=030; r=even_local(); if(r){fail_id+=r;return 1;}
    fail_id=040; r=odd_local(); if(r){fail_id+=r;return 1;}
    fail_id=0; return 0;
}
