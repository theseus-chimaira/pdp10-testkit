/* Named continuous arrays retain word origins across dynamic word strides.
 * Check global and frame objects, one evaluation per index, assignment
 * values, neighboring fields, escaped pointers and a nonword stride. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, vi, vj, vv;
struct rec {
    unsigned before:18;
    volatile unsigned word;
    signed int tag:7;
    unsigned after:11;
} __attribute__((packed));
struct odd {
    unsigned before:9;
    volatile unsigned word;
    unsigned after:9;
} __attribute__((packed));
static volatile struct rec g[2][3];
static volatile struct odd o[3];
static unsigned NI indirect_read(volatile struct rec *p, int i)
{
    return p[i].word;
}
static unsigned NI named_global(int i, int j, unsigned v)
{
    unsigned r = (g[i++][j++].word = v);
    if (i != 2 || j != 2 || r != v) return 1;
    return 0;
}
static int NI named_frame(int i, int j, unsigned v)
{
    volatile struct rec a[2][3];
    int x, y;
    for (x=0; x<2; ++x) for (y=0; y<3; ++y) {
        a[x][y].before = 0200000 + x*3+y;
        a[x][y].word = 0777777777777U;
        a[x][y].tag = -7;
        a[x][y].after = 0100+x*3+y;
    }
    if ((a[i++][j++].word=v) != v || i!=2 || j!=2) return 1;
    if (indirect_read(&a[1][0],1)!=v) return 2;
    for (x=0; x<2; ++x) for (y=0; y<3; ++y) {
        if (a[x][y].before != 0200000+x*3+y || a[x][y].tag != -7 ||
            a[x][y].after != 0100+x*3+y ||
            a[x][y].word != (x==1 && y==1 ? v : 0777777777777U)) return 3;
    }
    return 0;
}
int main(void)
{
    int i,j,k;
    static const unsigned values[] = {0, 1, 0777777, 0400000000000U,
                                      0123456701234U, 0777777777777U};
    for (k=0;k<6;++k) {
        vi=1; vj=1; vv=values[k];
        for (i=0;i<2;++i) for(j=0;j<3;++j) {
            g[i][j].before=0200000+i*3+j;
            g[i][j].word=0777777777777U;
            g[i][j].tag=-7;
            g[i][j].after=0100+i*3+j;
        }
        fail_id=1; if(named_global(vi,vj,vv))return 1;
        fail_id=2; if(indirect_read(&g[1][0],1)!=vv)return 1;
        fail_id=3;
        for(i=0;i<2;++i)for(j=0;j<3;++j)
            if(g[i][j].before!=0200000+i*3+j || g[i][j].tag!=-7 ||
               g[i][j].after!=0100+i*3+j ||
               g[i][j].word!=(i==1&&j==1?vv:0777777777777U))return 1;
        fail_id=4; if(named_frame(vi,vj,vv))return 1;
        fail_id=5;
        for(i=0;i<3;++i){o[i].before=0400+i;o[i].word=0;o[i].after=0700+i;}
        i=vi; if((o[i++].word=vv)!=vv||i!=2)return 1;
        for(i=0;i<3;++i)
            if(o[i].before!=0400+i||o[i].after!=0700+i||
               o[i].word!=(i==1?vv:0))return 1;
    }
    fail_id=0;return 0;
}
