/* Nested VLA scopes must restore both halves of the stack pointer;
   alloca must survive subsequent calls and restore the caller's frame. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned count=5;
static unsigned NI checksum(volatile unsigned *p,unsigned n)
{
    unsigned i,sum=0;
    for(i=0;i<n;++i) sum+=p[i];
    return sum;
}
static unsigned NI scoped(unsigned n)
{
    volatile unsigned *p=__builtin_alloca(n*sizeof(unsigned));
    unsigned i,j,ret=0;
    for(i=0;i<n;++i) p[i]=i+1;
    for(j=0;j<20;++j) {
        volatile unsigned v[n+1];
        for(i=0;i<n+1;++i) v[i]=i+2;
        ret+=checksum(v,n+1);
    }
    return ret+checksum(p,n);
}
int main(void)
{
    unsigned i;
    fail_id=1;
    for(i=0;i<20;++i)
        if(scoped(count)!=555U) return 1;
    fail_id=0;
    return 0;
}
