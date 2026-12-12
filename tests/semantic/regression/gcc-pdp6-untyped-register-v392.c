/* GNU apply/return forwarding through the existing register ABI. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned a = 1, b = 2, c = 3, d = 4;
unsigned NI target(unsigned x, unsigned y, unsigned z, unsigned w)
{
    return x + 7*y + 37*z + 121*w;
}
unsigned NI forward(unsigned x, unsigned y, unsigned z, unsigned w)
{
    void *args = __builtin_apply_args();
    void *result = __builtin_apply((void (*)())target, args, 0);
    __builtin_return(result);
}
int main(void)
{
    fail_id = 2;
    if (target(a,b,c,d) != 610U) return 2;
    fail_id = 1;
    if (forward(a,b,c,d) != 610U) return 1;
    fail_id = 0;
    return 0;
}
