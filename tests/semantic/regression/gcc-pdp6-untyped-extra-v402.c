/* Forward actual incoming arguments through an indirect call.  Test
   scalar, floating, hidden structure-result and untyped void wrappers. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a=1,b=2,c=3,d=4,e=5;
static volatile unsigned bytes;
struct triple { unsigned x,y,z; };
static unsigned NI scalar(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    return p+3*q+5*r+7*s+11*t;
}
static struct triple NI aggregate(unsigned p,unsigned q,unsigned r,unsigned s)
{
    struct triple v;
    v.x=p+q; v.y=r+s; v.z=p+3*q+5*r+7*s;
    return v;
}
static double NI floating(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    return 0.125*(p+3*q+5*r+7*s+11*t);
}
static unsigned (* volatile sf)(unsigned,unsigned,unsigned,unsigned,unsigned)=scalar;
static double (* volatile df)(unsigned,unsigned,unsigned,unsigned,unsigned)=floating;
static struct triple (* volatile af)(unsigned,unsigned,unsigned,unsigned)=aggregate;
static unsigned NI fs(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())sf,args,bytes));
}
static double NI fd(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())df,args,bytes));
}
static struct triple NI fa(unsigned p,unsigned q,unsigned r,unsigned s)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())af,args,bytes));
}
/* The documented GNU interface permits a void wrapper whose caller
   expects the forwarded result. Keep the call through a volatile
   function pointer to avoid optimizing the incompatible C cast. */
static void NI fv(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())sf,args,bytes));
}
static unsigned (* volatile vf)(unsigned,unsigned,unsigned,unsigned,unsigned)
    = (unsigned (*)(unsigned,unsigned,unsigned,unsigned,unsigned))fv;
int main(void)
{
    struct triple v;
    fail_id=2;
    if(scalar(a,b,c,d,e)!=105U || floating(a,b,c,d,e)!=13.125) return 2;
    v=aggregate(a,b,c,d);
    if(v.x!=3 || v.y!=7 || v.z!=50) return 2;
    bytes=sizeof(unsigned);
    fail_id=10;
    if(fs(a,b,c,d,e)!=105U) return 10;
    fail_id=11;
    if(fd(a,b,c,d,e)!=13.125) return 11;
    fail_id=12;
    if(vf(a,b,c,d,e)!=105U) return 12;
    fail_id=13;
    v=fa(a,b,c,d);
    if(v.x!=3 || v.y!=7 || v.z!=50) return 13;
    fail_id=0;
    return 0;
}
