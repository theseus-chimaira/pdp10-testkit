/* Native byte slots for a packed sixteen-bit scalar, including the two
 * low bits outside the field.  Inspect the physical representation via
 * volatile byte accesses, independently of scalar lowering. */
#define NI __attribute__((noinline))
typedef unsigned int u16 __attribute__((size(16)));
typedef int s16 __attribute__((size(16)));
struct urec { unsigned char before; u16 value; unsigned char after[4]; }
    __attribute__((packed));
struct srec { unsigned char before; s16 value; unsigned char after[4]; }
    __attribute__((packed));
static struct urec u[4];
static struct srec s[4];
volatile unsigned fail_id, __test_exit, input, selected;
static unsigned NI put_u(struct urec *p, unsigned v)
{
    struct urec *volatile q=p;
    return (q->value=(u16)v);
}
static int NI put_s(struct srec *p, unsigned v)
{
    struct srec *volatile q=p;
    return (q->value=(s16)v);
}
static unsigned NI get_u(const struct urec *p) { return p->value; }
static int NI get_s(const struct srec *p) { return p->value; }
static void NI vput_u(volatile struct urec *p, unsigned v) { p->value=(u16)v; }
static void NI vput_s(volatile struct srec *p, unsigned v) { p->value=(s16)v; }
static unsigned NI vget_u(volatile struct urec *p) { return p->value; }
static int NI vget_s(volatile struct srec *p) { return p->value; }
static void NI init(volatile unsigned char *p, unsigned pad)
{
    unsigned i,j;
    for(i=0;i<4;++i) {
        p[7*i]=0100+i; p[7*i+1]=0377; p[7*i+2]=0400|pad;
        for(j=3;j<7;++j) p[7*i+j]=0200+4*i+j;
    }
}
static int NI check(volatile unsigned char *p, unsigned at,
                    unsigned raw, unsigned pad)
{
    unsigned i,j,v;
    for(i=0;i<4;++i) {
        v=i==at?raw:077700;
        if(p[7*i]!=0100+i || p[7*i+1]!=(v>>7)
           || p[7*i+2]!=(((v&0177)<<2)|pad)) return 1;
        for(j=3;j<7;++j) if(p[7*i+j]!=0200+4*i+j)return 1;
    }
    return 0;
}
int main(void)
{
    static const unsigned values[]={0,1,0177,0200,077777,0100000,0177777,0123456};
    volatile unsigned char *ub=(volatile unsigned char *)u;
    volatile unsigned char *sb=(volatile unsigned char *)s;
    unsigned i,k,pad,v;
    int sv;
    fail_id=1; if(sizeof(struct urec)!=7||sizeof(struct srec)!=7)return 1;
    for(pad=0;pad<4;++pad)for(k=0;k<8;++k)for(i=0;i<4;++i) {
        init(ub,pad); init(sb,pad); input=values[k]; selected=i;
        v=input; sv=(v&0100000)?(int)v-0200000:(int)v;
        fail_id=2; if(put_u(u+selected,input)!=v||get_u(u+i)!=v)return 1;
        fail_id=3; if(put_s(s+selected,input)!=sv||get_s(s+i)!=sv)return 1;
        fail_id=4; if(check(ub,i,v,pad)||check(sb,i,v,pad))return 1;
        v=0177777-v; sv=(v&0100000)?(int)v-0200000:(int)v;
        vput_u(u+selected,v); vput_s(s+selected,v);
        fail_id=5; if(vget_u(u+i)!=v||vget_s(s+i)!=sv)return 1;
        fail_id=6; if(check(ub,i,v,pad)||check(sb,i,v,pad))return 1;
    }
    fail_id=0; return 0;
}
