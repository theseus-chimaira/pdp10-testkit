/* ABI aggregate return boundaries: all four register words, then an
   invisible caller-provided result pointer with a stack argument. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a=1,b=2,c=3,d=4;
static volatile unsigned bytes;
struct four { unsigned a,b,c,d; };
struct five { unsigned a,b,c,d,e; };
static struct four NI four(unsigned x,unsigned y,unsigned z,unsigned w)
{
    struct four v;
    v.a=x+1; v.b=y+2; v.c=z+3; v.d=w+4;
    return v;
}
static struct five NI five(unsigned x,unsigned y,unsigned z,unsigned w)
{
    struct five v;
    v.a=x+1; v.b=y+2; v.c=z+3; v.d=w+4; v.e=x+y+z+w;
    return v;
}
static struct four NI f4(unsigned x,unsigned y,unsigned z,unsigned w)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())four,args,0));
}
static struct five NI f5(unsigned x,unsigned y,unsigned z,unsigned w)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())five,args,bytes));
}
int main(void)
{
    struct four q;
    struct five r;
    fail_id=2;
    q=four(a,b,c,d); r=five(a,b,c,d);
    if(q.a!=2 || q.b!=4 || q.c!=6 || q.d!=8 ||
       r.a!=2 || r.b!=4 || r.c!=6 || r.d!=8 || r.e!=10) return 2;
    fail_id=1;
    q=f4(a,b,c,d);
    if(q.a!=2 || q.b!=4 || q.c!=6 || q.d!=8) return 1;
    bytes=sizeof(unsigned);
    fail_id=3;
    r=f5(a,b,c,d);
    if(r.a!=2 || r.b!=4 || r.c!=6 || r.d!=8 || r.e!=10) return 3;
    fail_id=0;
    return 0;
}
