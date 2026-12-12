/* V194 value oracle with existing V202 access markers around put_h. */
/* Combine variable word and byte strides in a single packed scalar
 * path. Use different initial values for every field and element. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, input, row_index, col_index;
struct cell {
    unsigned before:7;
    signed int s:9;
    unsigned u:16;
    unsigned h:18;
    unsigned after:4;
} __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
volatile struct outer g[2];
volatile unsigned phase_v1186;

static int NI put_s(unsigned i,unsigned j,int v)
{
    return g[i].a[j].s=v;
}
static unsigned NI put_u(unsigned i,unsigned j,unsigned v)
{
    return g[i].a[j].u=v;
}
static unsigned NI put_h(volatile struct outer *p,unsigned i,unsigned j,
                         unsigned v)
{
    unsigned x=i,y=j;
    unsigned r=(p[x++].a[y++].h=v);
    if(x!=i+1 || y!=j+1)return ~v;
    return r;
}
static int NI get_s(unsigned i,unsigned j) { return g[i].a[j].s; }
static unsigned NI get_u(unsigned i,unsigned j) { return g[i].a[j].u; }
static unsigned NI get_h(unsigned i,unsigned j) { return g[i].a[j].h; }

int main(void)
{
    static const unsigned values[]={0,1,0377,0400,0777,01000,
        077777,0100000,0177777,0377777,0400000,0777777,
        0123456701234U,0777777777777U};
    unsigned k,i,j,x,y,v,low,result;
    int sign;
    for(k=0;k<sizeof(values)/sizeof(values[0]);++k) {
        input=values[k]; v=input;
        low=v&0777;sign=(int)(low&0400?low|~0777U:low);
        for(x=0;x<2;++x) {
            g[x].head=0123456701234U+x;
            g[x].tail=0765432107654U-x;
            for(y=0;y<4;++y) {
                g[x].a[y].before=010+x*4+y;
                g[x].a[y].s=-1-(int)(x*4+y);
                g[x].a[y].u=0100+x*4+y;
                g[x].a[y].h=0200+x*4+y;
                g[x].a[y].after=1+x*4+y;
            }
        }
        for(i=0;i<2;++i)for(j=0;j<4;++j) {
            row_index=i;col_index=j;
            fail_id=1;if(put_s(row_index,col_index,(int)v)!=sign ||
                         get_s(row_index,col_index)!=sign)return 1;
            fail_id=2;if(put_u(row_index,col_index,v)!=(v&0177777) ||
                         get_u(row_index,col_index)!=(v&0177777))return 1;
            fail_id=3;
            phase_v1186=1;
            result=put_h(g,row_index,col_index,v);
            phase_v1186=0;
            if(result!=(v&0777777) ||
               get_h(row_index,col_index)!=(v&0777777))return 1;
            fail_id=4;
            for(x=0;x<2;++x) {
                if(g[x].head!=0123456701234U+x ||
                   g[x].tail!=0765432107654U-x)return 1;
                for(y=0;y<4;++y) {
                    int done=x*4+y<=i*4+j;
                    if(g[x].a[y].before!=010+x*4+y ||
                       g[x].a[y].after!=1+x*4+y ||
                       g[x].a[y].s!=(done?sign:-1-(int)(x*4+y)) ||
                       g[x].a[y].u!=(done?v&0177777:0100+x*4+y) ||
                       g[x].a[y].h!=(done?v&0777777:0200+x*4+y))return 1;
                }
            }
        }
    }
    fail_id=0;return 0;
}
