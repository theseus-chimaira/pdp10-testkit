/* Aligned nine-bit fields use the byte path rather than word slicing.
 * A by-value word-addressed root mixes two independent array strides. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, row_index, col_index;
struct cell {
    unsigned before:9;
    signed int s:9;
    unsigned u:9;
    unsigned h:18;
    unsigned after:9;
} __attribute__((packed));
struct row { unsigned head; struct cell a[4]; unsigned tail; };
struct box { unsigned first; struct row r[2]; unsigned last; };
static struct box b;

static int NI update(volatile struct box p,unsigned i,unsigned j,int v)
{
    unsigned x=i,y=j,a,c;
    unsigned low=(unsigned)v&0777;
    int e=(int)(low&0400?low|~0777U:low);
    fail_id=1;
    if((p.r[x++].a[y++].s=v)!=e || x!=i+1 || y!=j+1)return 1;
    fail_id=2;
    if((p.r[i].a[j].u=(unsigned)v)!=low)return 1;
    fail_id=3;
    if(p.first!=0123456701234U || p.last!=0765432107654U)return 1;
    for(a=0;a<2;++a) {
        if(p.r[a].head!=0111+a || p.r[a].tail!=0222+a)return 1;
        for(c=0;c<4;++c) {
            unsigned n=a*4+c;
            int selected=a==i && c==j;
            if(p.r[a].a[c].before!=010+n || p.r[a].a[c].after!=020+n ||
               p.r[a].a[c].h!=030+n ||
               p.r[a].a[c].s!=(selected?e:-1-(int)n) ||
               p.r[a].a[c].u!=(selected?low:040+n))return 1;
        }
    }
    return 0;
}
static int NI check(unsigned v)
{
    unsigned i,j;
    for(i=0;i<2;++i)for(j=0;j<4;++j) {
        row_index=i;col_index=j;
        if(update(b,row_index,col_index,(int)v))return 1;
    }
    fail_id=4;
    if(b.first!=0123456701234U || b.last!=0765432107654U)return 1;
    for(i=0;i<2;++i) {
        if(b.r[i].head!=0111+i || b.r[i].tail!=0222+i)return 1;
        for(j=0;j<4;++j) {
            unsigned n=i*4+j;
            if(b.r[i].a[j].before!=010+n || b.r[i].a[j].after!=020+n ||
               b.r[i].a[j].h!=030+n || b.r[i].a[j].s!=-1-(int)n ||
               b.r[i].a[j].u!=040+n)return 1;
        }
    }
    return 0;
}
int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,01000,
        0123456701234U,0400000000000U,0777777777777U};
    unsigned i,j,k;
    b.first=0123456701234U;b.last=0765432107654U;
    for(i=0;i<2;++i) {
        b.r[i].head=0111+i;b.r[i].tail=0222+i;
        for(j=0;j<4;++j) {
            unsigned n=i*4+j;
            b.r[i].a[j].before=010+n;b.r[i].a[j].after=020+n;
            b.r[i].a[j].h=030+n;b.r[i].a[j].s=-1-(int)n;
            b.r[i].a[j].u=040+n;
        }
    }
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k];if(check(input))return 1;
    }
    fail_id=0;return 0;
}
