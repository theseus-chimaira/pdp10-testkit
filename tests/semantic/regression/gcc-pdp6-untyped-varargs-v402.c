#include <varargs.h>
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a=1,b=2,c=3,d=4,e=5;
static unsigned NI target(unsigned p,unsigned q,unsigned r,unsigned s,unsigned t)
{
    return p+3*q+5*r+7*s+11*t;
}
static unsigned NI forward(va_alist)
    va_dcl
{
    void *args=__builtin_apply_args();
    __builtin_return(__builtin_apply((void (*)())target,args,sizeof(unsigned)));
}
int main(void)
{
    fail_id=1;
    if(forward(a,b,c,d,e)!=105U) return 1;
    fail_id=0;
    return 0;
}
