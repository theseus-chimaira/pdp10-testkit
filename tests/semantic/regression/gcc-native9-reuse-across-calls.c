/* Reusing the pure native9 selector across calls must not also
 * reuse mutable byte values.  Exercise each selector position and
 * the adjacent word crossings; each call changes its successor's
 * input byte. */
#define NI __attribute__((noinline))
static unsigned char bytes[64];
static volatile unsigned selected, phase;
volatile unsigned fail_id, __test_exit;
static int NI check(unsigned char *p, unsigned char *q, int value)
{
    unsigned i=selected, k=phase;
    if (p!=bytes+i || q!=bytes+i-k-2 || value!=q[1])
        return 0;
    *q=(unsigned char)(0700+k);
    phase=k+1;
    return 1;
}
static int NI probe(unsigned i)
{
    if (!check(bytes+i, bytes+i-2, bytes[i-1])) return 0;
    if (!check(bytes+i, bytes+i-3, bytes[i-2])) return 0;
    if (!check(bytes+i, bytes+i-4, bytes[i-3])) return 0;
    if (!check(bytes+i, bytes+i-5, bytes[i-4])) return 0;
    if (!check(bytes+i, bytes+i-6, bytes[i-5])) return 0;
    if (!check(bytes+i, bytes+i-7, bytes[i-6])) return 0;
    return 1;
}
int main(void)
{
    unsigned i,j;
    for(i=12;i<24;++i) {
        for(j=0;j<64;++j) bytes[j]=(unsigned char)(j+1);
        selected=i;
        phase=0;
        fail_id=1;
        if(!probe(selected) || phase!=6) return 1;
        fail_id=2;
        for(j=0;j<64;++j)
            if(bytes[j]!=(j>=i-7 && j<=i-2 ? 0700+i-j-2 : j+1))
                return 1;
    }
    fail_id=0;
    return 0;
}
