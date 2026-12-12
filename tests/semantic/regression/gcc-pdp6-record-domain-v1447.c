/* Defined C record-array addressing: member offsets, negative indices and
 * one-past formation. No fabricated pointers or out-of-object accesses. */
#define NI __attribute__((noinline))
struct pair_v1447 { unsigned char c; short s; };
struct group_v1447 { struct pair_v1447 a[3]; };
static struct group_v1447 global_v1447 = {{{0401,-17},{0402,-19},{0403,-21}}};
volatile int index_v1447;
volatile unsigned fail_id;
static short *NI member_v1447(struct group_v1447 *p, int i)
{
    return &p->a[i].s;
}
static struct pair_v1447 *NI element_v1447(struct group_v1447 *p, int i)
{
    return &p->a[i];
}
static short *NI back_member_v1447(struct pair_v1447 *p, int i)
{
    return &p[i].s;
}
static int NI check_v1447(struct group_v1447 *p)
{
    struct pair_v1447 *end;
    int i, j;
    for (i=0;i<3;i++) {
        index_v1447=i; j=index_v1447;
        fail_id=1; if (*member_v1447(p,j)!=-17-2*i) return 1;
        fail_id=2; if (element_v1447(p,j)->c!=0401+i) return 2;
        fail_id=3; if (member_v1447(p,j)!=&element_v1447(p,j)->s) return 3;
    }
    index_v1447=3; end=element_v1447(p,index_v1447);
    fail_id=4; if (end!=p->a+3 || end-p->a!=3) return 4;
    for (i=1;i<=3;i++) {
        index_v1447=-i; j=index_v1447;
        fail_id=5; if (*back_member_v1447(end,j)!=-23+2*i) return 5;
        fail_id=6; if (back_member_v1447(end,j)!=member_v1447(p,3-i)) return 6;
    }
    index_v1447=-1;
    *back_member_v1447(end,index_v1447)=-37;
    fail_id=7; if (p->a[2].s!=-37 || p->a[2].c!=0403 || p->a[1].s!=-19) return 7;
    return 0;
}
int main(void)
{
    struct group_v1447 local={{{0401,-17},{0402,-19},{0403,-21}}};
    if (check_v1447(&global_v1447) || check_v1447(&local)) return 1;
    fail_id=0; return 0;
}
