/* Word-addressed indirect record origins with an even non-word stride.
 * Check exactly-once pointer/index evaluation, signed row displacement,
 * and all neighboring bytes after a dynamic full-word assignment. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, input, index_value, calls;
struct cell { unsigned before:9; unsigned word; unsigned after:9; }
    __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static volatile struct outer g[2];
static volatile struct outer *volatile saved;
static volatile struct outer * NI origin(void)
{
    ++calls;
    return saved;
}
static unsigned NI update(int row,unsigned index,unsigned value)
{
    unsigned j=index;
    unsigned v=(origin()[row].a[j++].word=value);
    if(j!=index+1)return ~value;
    return v;
}
static unsigned NI load(int row,unsigned index)
{
    unsigned j=index;
    unsigned v=origin()[row].a[j++].word;
    if(j!=index+1)return ~v;
    return v;
}
static unsigned NI field(volatile unsigned char *p,unsigned pos,unsigned len)
{
    unsigned r=0,i;
    for(i=0;i<len;++i,++pos)r=(r<<1)|((p[pos/9]>>(8-pos%9))&1);
    return r;
}
int main(void)
{
    static const unsigned patterns[]={0,1,0777,0123456701234U,
                                      0400000000000U,0777777777777U};
    unsigned i,j,k,x,y,v;
    volatile unsigned char *p;
    fail_id=1;if(sizeof(struct cell)!=6)return 1;
    for(k=0;k<sizeof(patterns)/sizeof(patterns[0]);++k) {
        input=patterns[k];v=input;
        for(i=0;i<2;++i)for(j=0;j<4;++j) {
            for(x=0;x<2;++x) {
                g[x].head=0123456701234U+x;
                g[x].tail=0765432107654U-x;
                for(y=0;y<4;++y) {
                    g[x].a[y].before=010+x*4+y;
                    g[x].a[y].after=020+x*4+y;
                    g[x].a[y].word=x*4+y+1;
                }
            }
            saved=&g[1]; calls=0; index_value=j;
            fail_id=2;if(update((int)i-1,index_value,v)!=v||calls!=1)return 1;
            fail_id=3;if(load((int)i-1,index_value)!=v||calls!=2)return 1;
            for(x=0;x<2;++x) {
                fail_id=4;if(g[x].head!=0123456701234U+x||
                              g[x].tail!=0765432107654U-x)return 1;
                p=(volatile unsigned char *)&g[x].a[0];
                for(y=0;y<4;++y,p+=6) {
                    fail_id=5;if(field(p,0,9)!=010+x*4+y||
                      field(p,45,9)!=020+x*4+y||
                      field(p,9,36)!=(x==i&&y==j?v:x*4+y+1))return 1;
                }
            }
        }
    }
    fail_id=0;return 0;
}
