/* Forward a single stack word after all four argument ACs. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a=1,b=2,c=3,d=4,e=5;
unsigned NI target(unsigned x,unsigned y,unsigned z,unsigned w,unsigned t)
{
    return x+7*y+37*z+121*w+501*t;
}
unsigned NI forward(unsigned x,unsigned y,unsigned z,unsigned w,unsigned t)
{
    void *args=__builtin_apply_args();
    void *result=__builtin_apply((void (*)())target,args,sizeof(unsigned));
    __builtin_return(result);
}
int main(void)
{
    fail_id = 2;
    if (target(a,b,c,d,e) != 3115U) return 2;
    fail_id=1;
    if(forward(a,b,c,d,e)!=3115U) return 1;
    fail_id=0;
    return 0;
}
