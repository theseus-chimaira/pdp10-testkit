/* Address of a nested packed record must alias the original object. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, vi, vj;
struct cell { unsigned before:7; signed int s:9; unsigned u:16;
              unsigned h:18; unsigned after:4; } __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static volatile struct outer g[2];
static volatile struct cell * NI address(unsigned i, unsigned j)
{
    return &g[i].a[j];
}
int main(void)
{
    unsigned x,y,i,j; volatile struct cell *p;
    for(x=0;x<2;++x)for(y=0;y<4;++y) {
        g[x].a[y].before=010+x*4+y;
        g[x].a[y].u=0100+x*4+y;
    }
    for(x=0;x<2;++x)for(y=0;y<4;++y) {
        vi=x; vj=y; i=vi; j=vj;
        fail_id=1; p=address(vi,vj);
        if(p->before!=010+x*4+y || p->u!=0100+x*4+y)return 1;
        fail_id=2; p->u=0777;
        if(g[x].a[y].u!=0777)return 1;
        fail_id=3; p=&g[i++].a[j++];
        if(i!=x+1||j!=y+1||p->u!=0777)return 1;
        fail_id=4; p->u=0100+x*4+y;
        if(g[x].a[y].u!=0100+x*4+y)return 1;
    }
    fail_id=0;return 0;
}
