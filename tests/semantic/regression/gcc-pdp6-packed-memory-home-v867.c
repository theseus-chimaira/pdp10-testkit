/* By-value memory homes and named record allocations use physical
 * word origins, including packed records with non-word byte strides. */
#define NI __attribute__((noinline))
volatile unsigned fail_id, __test_exit, index_value, input;
struct cell { unsigned before:7; int s:9; unsigned u:16;
              unsigned h:18; unsigned after:4; } __attribute__((packed));
struct box { unsigned lead:9; struct cell a[4]; unsigned tail:9; }
    __attribute__((packed));
struct outer { unsigned head; struct cell a[4]; unsigned tail; };
static unsigned NI field(volatile unsigned char *p,unsigned pos,unsigned len)
{
    unsigned r=0,i;
    for(i=0;i<len;++i,++pos)r=(r<<1)|((p[pos/9]>>(8-pos%9))&1);
    return r;
}
#define INIT(b) do { \
    unsigned j; for(j=0;j<4;++j) { \
        (b).a[j].before=010+j; (b).a[j].s=-1; \
        (b).a[j].u=012345; (b).a[j].h=0654321; \
        (b).a[j].after=3+j; } } while(0)
#define CHECK_FIELDS(b) do { \
    unsigned j,k,low; int sv; volatile unsigned char *p; \
    if(sizeof((b).a[0])!=6)return 1; \
    low=v&0777; sv=(int)low; if(low&0400)sv-=01000; \
    k=index_value; j=k; \
    if(((b).a[j++].s=(int)v)!=sv || j!=k+1)return 2; \
    if(((b).a[k].u=v)!=(v&0177777))return 3; \
    if(((b).a[k].h=v)!=(v&0777777))return 4; \
    if((b).a[k].s!=sv || (b).a[k].u!=(v&0177777) || \
       (b).a[k].h!=(v&0777777))return 5; \
    p=(volatile unsigned char *)&(b).a[0]; \
    for(j=0;j<4;++j,p+=6) { \
        if(field(p,0,7)!=010+j || field(p,50,4)!=3+j || \
           field(p,7,9)!=(j==k?low:0777) || \
           field(p,16,16)!=(j==k?(v&0177777):012345) || \
           field(p,32,18)!=(j==k?(v&0777777):0654321))return 6; \
    } } while(0)
static int NI packed_value(struct box b,unsigned v)
{ CHECK_FIELDS(b); return b.lead!=0123||b.tail!=0456; }
static int NI volatile_value(volatile struct box b,unsigned v)
{ CHECK_FIELDS(b); return b.lead!=0123||b.tail!=0456; }
static int NI outer_value(volatile struct outer b,unsigned v)
{ CHECK_FIELDS(b); return b.head!=0123456701234U||b.tail!=0765432107654U; }
static int NI local(unsigned v)
{
    volatile struct box b; INIT(b); b.lead=0123; b.tail=0456;
    CHECK_FIELDS(b); return b.lead!=0123||b.tail!=0456;
}
int main(void)
{
    struct box b; struct outer o; unsigned i,j,r,v;
    static const unsigned patterns[]={0,0400,0123456701234U,0777777777777U};
    INIT(b); INIT(o); b.lead=0123; b.tail=0456;
    o.head=0123456701234U; o.tail=0765432107654U;
    for(i=0;i<4;++i) {
        input=patterns[i]; v=input;
        for(j=0;j<4;++j) {
            index_value=j;
            fail_id=010; r=packed_value(b,v); if(r){fail_id+=r;return 1;}
            fail_id=020; r=volatile_value(b,v); if(r){fail_id+=r;return 1;}
            fail_id=030; r=outer_value(o,v); if(r){fail_id+=r;return 1;}
            fail_id=040; r=local(v); if(r){fail_id+=r;return 1;}
            fail_id=050;
            if(b.a[j].s!=-1||b.a[j].u!=012345||b.a[j].h!=0654321||
               o.a[j].s!=-1||o.a[j].u!=012345||o.a[j].h!=0654321)return 1;
        }
    }
    fail_id=0;return 0;
}
