/* Exercise both native halfword positions, signed endpoints and
 * neighboring fields of a 54-bit packed record.  The byte oracle is
 * independent of the scalar field lowering. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, index_value, input;
struct cell {
    signed int s:18;
    unsigned u:18;
    signed int t:1;
    unsigned v:17;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static volatile struct outer g[2];
static unsigned NI field(volatile unsigned char *p, unsigned pos,
                         unsigned len)
{
    unsigned r=0, i;
    for(i=0;i<len;++i,++pos)
        r=(r<<1)|((p[pos/9]>>(8-pos%9))&1);
    return r;
}
static int NI exercise(void)
{
    static const unsigned patterns[]={0,1,0377777,0400000,0777777,
                                      0777777777777U};
    unsigned k,x,y,j,v,low;
    int s,t;
    volatile unsigned char *p;
    if(sizeof(struct cell)!=6)return 1;
    for(k=0;k<sizeof(patterns)/sizeof(patterns[0]);++k) {
        input=patterns[k]; v=input;
        low=v&0777777;
        s=(int)low; if(low&0400000)s-=01000000;
        t=(v&1)?-1:0;
        for(x=0;x<2;++x) {
            g[x].head=0123456701234U+x;
            g[x].tail=0765432107654U-x;
            for(y=0;y<4;++y) {
                g[x].a[y].s=-1;
                g[x].a[y].u=0100+x*4+y;
                g[x].a[y].t=-1;
                g[x].a[y].v=0200+x*4+y;
            }
        }
        for(x=0;x<2;++x)for(y=0;y<4;++y) {
            index_value=y; j=index_value;
            if((g[x].a[j++].s=(int)v)!=s || j!=y+1)return 2;
            if(g[x].a[index_value].s!=s)return 3;
            if((g[x].a[index_value].t=(int)v)!=t ||
               g[x].a[index_value].t!=t)return 4;
            if((g[x].a[index_value].v=v)!=(v&0377777) ||
               g[x].a[index_value].v!=(v&0377777))return 5;
            if(g[x].a[index_value].u!=0100+x*4+y)return 6;
        }
        for(x=0;x<2;++x) {
            if(g[x].head!=0123456701234U+x ||
               g[x].tail!=0765432107654U-x)return 7;
            p=(volatile unsigned char *)&g[x].a[0];
            for(y=0;y<4;++y,p+=6) {
                if(field(p,0,18)!=low || field(p,18,18)!=0100+x*4+y ||
                   field(p,36,1)!=(v&1) || field(p,37,17)!=(v&0377777))
                    return 8;
            }
        }
    }
    return 0;
}
int main(void)
{
    fail_id=exercise(); return fail_id!=0;
}
