/* Two variable subscripts, automatic array, volatile member-only
 * accesses and a continuous packed record with whole-word extent. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, row_index, col_index, input;
struct rec {
    unsigned before:18;
    volatile unsigned word;
    signed int tag:7;
    unsigned after:11;
} __attribute__((packed));
static struct rec g[2][3];

static unsigned NI update(unsigned i,unsigned j,unsigned v)
{
    return g[i][j].word=v;
}
static unsigned NI readback(unsigned i,unsigned j)
{
    return g[i][j].word;
}
static int NI local(unsigned v,unsigned x,unsigned y)
{
    volatile struct rec a[2][3];
    unsigned i,j;
    for(i=0;i<2;++i)for(j=0;j<3;++j) {
        a[i][j].before=i*3+j+1;
        a[i][j].tag=-7;
        a[i][j].after=0100+i*3+j;
        a[i][j].word=0;
    }
    if((a[x][y].word=v)!=v)return 1;
    for(i=0;i<2;++i)for(j=0;j<3;++j)
        if(a[i][j].before!=i*3+j+1 || a[i][j].tag!=-7 ||
           a[i][j].after!=0100+i*3+j ||
           a[i][j].word!=(i==x && j==y?v:0))return 1;
    return 0;
}
int main(void)
{
    static const unsigned values[]={0,1,0777,01000,0777777,
        01000000,0123456701234U,0400000000000U,0777777777777U};
    unsigned i,j,k,x,y,v;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k];v=input;
        for(i=0;i<2;++i)for(j=0;j<3;++j) {
            g[i][j].before=i*3+j+1;
            g[i][j].tag=-7;
            g[i][j].after=0100+i*3+j;
            g[i][j].word=0;
        }
        for(i=0;i<2;++i)for(j=0;j<3;++j) {
            row_index=i;col_index=j;
            fail_id=1;if(update(row_index,col_index,v)!=v ||
                         readback(row_index,col_index)!=v)return 1;
            fail_id=2;for(x=0;x<2;++x)for(y=0;y<3;++y)
                if(g[x][y].before!=x*3+y+1 || g[x][y].tag!=-7 ||
                   g[x][y].after!=0100+x*3+y ||
                   g[x][y].word!=(x*3+y<=i*3+j?v:0))return 1;
            fail_id=3;if(local(v,row_index,col_index))return 1;
        }
    }
    fail_id=0;return 0;
}
