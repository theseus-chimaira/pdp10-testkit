/* Native halfword members beginning in both physical halfwords.
 * The guard words and independent raw words verify the actual slice. */
#define NI __attribute__((noinline))
struct left_v1592 { int lead; short a[4]; int tail; };
struct right_v1592 { int lead; short tag; short a[4]; short guard; int tail; };
union left_words { struct left_v1592 s; unsigned long w[4]; };
union right_words { struct right_v1592 s; unsigned long w[5]; };
volatile int index_v1592;
volatile unsigned fail_id;
short *NI left_addr_v1592(struct left_v1592 *p, int i) { return &p->a[i]; }
short *NI right_addr_v1592(struct right_v1592 *p, int i) { return &p->a[i]; }
static int NI left_update(volatile struct left_v1592 *p,int i,int d)
{
    short v=(p->a[i++]+=d); return v+i;
}
static int NI right_update(volatile struct right_v1592 *p,int i,int d)
{
    short v=(p->a[i++]+=d); return v+i;
}
int main(void)
{
    union left_words l;
    union right_words r;
    int i,j;
    l.w[0]=12345UL; l.w[1]=((unsigned long)0777770<<18)|7UL;
    l.w[2]=((unsigned long)0777760<<18)|15UL; l.w[3]=65432UL;
    r.w[0]=12345UL; r.w[1]=((unsigned long)0123<<18)|0777770UL;
    r.w[2]=((unsigned long)7<<18)|0777760UL;
    r.w[3]=((unsigned long)15<<18)|0456UL; r.w[4]=65432UL;
    for(i=0;i<4;i++) {
        static const int initial[]={-8,7,-16,15};
        index_v1592=i;j=index_v1592;
        fail_id=1; if(*left_addr_v1592(&l.s,j)!=initial[i]) return 1;
        fail_id=2; if(*right_addr_v1592(&r.s,j)!=initial[i]) return 2;
        fail_id=3; if(left_update(&l.s,j,3)!=initial[i]+3+i+1) return 3;
        fail_id=4; if(right_update(&r.s,j,3)!=initial[i]+3+i+1) return 4;
    }
    fail_id=5;
    if(l.w[0]!=12345UL || l.w[1]!=((0777773UL<<18)|10UL)
       || l.w[2]!=((0777763UL<<18)|18UL) || l.w[3]!=65432UL) return 5;
    fail_id=6;
    if(r.w[0]!=12345UL || r.w[1]!=((0123UL<<18)|0777773UL)
       || r.w[2]!=((10UL<<18)|0777763UL) || r.w[3]!=((18UL<<18)|0456UL)
       || r.w[4]!=65432UL) return 6;
    index_v1592=4;
    fail_id=7; if(left_addr_v1592(&l.s,index_v1592)!=l.s.a+4
       || right_addr_v1592(&r.s,index_v1592)!=r.s.a+4) return 7;
    fail_id=0; return 0;
}
