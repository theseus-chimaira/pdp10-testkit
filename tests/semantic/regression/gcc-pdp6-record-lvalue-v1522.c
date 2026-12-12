/* Native halfword lvalues at both incoming byte origins, with independent
 * physical-word checks. All indices designate elements of a live object. */
#define NI __attribute__((noinline))
struct pair_v1513 { short l; unsigned short r; };
struct group_v1513 { struct pair_v1513 a[3]; };
struct packed_v1513 { short lead; struct group_v1513 g; short tail; }
    __attribute__((packed));
union aligned_v1513 { struct group_v1513 g; unsigned long w[3]; };
union embedded_v1513 { struct packed_v1513 p; unsigned long w[4]; };
static union aligned_v1513 a;
static union embedded_v1513 e;
volatile int index_v1513;
volatile unsigned fail_id;
static unsigned NI read_right(struct group_v1513 *p, int i)
{
    return p->a[i].r;
}
static int NI read_left(struct group_v1513 *p, int i)
{
    return p->a[i].l;
}
static unsigned NI write_right(struct group_v1513 *p, int i, unsigned v)
{
    unsigned short r = (p->a[i++].r = v);
    return (unsigned)r + (unsigned)i;
}
static int NI write_left(struct group_v1513 *p, int i, int v)
{
    short r = (p->a[i++].l = v);
    return (int)r + i;
}
static unsigned NI read_back(struct pair_v1513 *p, int i)
{
    return p[i].r;
}
static void NI write_back(struct pair_v1513 *p, int i, unsigned v)
{
    p[i].r = v;
}
/* Volatile direct member access must keep the actual pointer selector. */
static unsigned NI vread_right(volatile struct pair_v1513 *p)
{
    return p->r;
}
static int NI vread_left(volatile struct pair_v1513 *p)
{
    return p->l;
}
static void NI vwrite_right(volatile struct pair_v1513 *p, unsigned v)
{
    p->r = v;
}
static int NI check(struct group_v1513 *p, unsigned long *w, int origin)
{
    int i, j;
    struct pair_v1513 *end;
    for (i=0;i<3;i++) {
        index_v1513=i; j=index_v1513;
        fail_id=1; if (read_left(p,j)!=-11-i) return 1;
        fail_id=2; if (read_right(p,j)!=(unsigned)(0200001+i)) return 2;
        fail_id=3; if (write_left(p,j,-21-i)!=-20) return 3;
        fail_id=4; if (write_right(p,j,0377770U+i)!=0377771U+2*i) return 4;
        fail_id=5;
        if ((origin ? w[i]&0777777UL : w[i]>>18) != (unsigned long)((-21-i)&0777777)) return 5;
        if ((origin ? w[i+1]>>18 : w[i]&0777777UL) != 0377770UL+i) return 5;
    }
    end=p->a+3;
    for (i=1;i<=3;i++) {
        index_v1513=-i; j=index_v1513;
        fail_id=6; if (read_back(end,j)!=0377773U-i) return 6;
        write_back(end,j,0111U+i);
        fail_id=7; if (read_right(p,3-i)!=0111U+i) return 7;
        fail_id=8;
        if ((origin ? w[4-i]>>18 : w[3-i]&0777777UL)!=0111UL+i) return 8;
    }
    for (i=0;i<3;i++) {
        index_v1513=i; j=index_v1513;
        fail_id=11;
        if(vread_left(&p->a[j])!=-21-i || vread_right(&p->a[j])!=0114U-i) return 11;
        vwrite_right(&p->a[j],0201U+i);
        fail_id=12;
        if ((origin ? w[i+1]>>18 : w[i]&0777777UL)!=0201UL+i) return 12;
        if ((origin ? w[i]&0777777UL : w[i]>>18)!=(unsigned long)((-21-i)&0777777)) return 12;
    }
    return 0;
}
int main(void)
{
    int i;
    unsigned long l, r;
    e.w[0]=0123UL<<18;
    for(i=0;i<3;i++) {
        l=(unsigned long)((-11-i)&0777777);
        r=0200001UL+i;
        a.w[i]=(l<<18)|r;
        e.w[i]|=l;
        e.w[i+1]=r<<18;
    }
    e.w[3]|=0456UL;
    fail_id=9;
    if(sizeof(struct group_v1513)!=12 || sizeof(struct packed_v1513)!=16) return 9;
    if(check(&a.g,a.w,0)) return 1;
    if(check(&e.p.g,e.w,1)) return 1;
    fail_id=10;
    if((e.w[0]>>18)!=0123 || (e.w[3]&0777777UL)!=0456) return 10;
    fail_id=0; return 0;
}
