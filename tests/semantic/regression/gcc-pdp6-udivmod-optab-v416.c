/* Exercise both result positions, high-bit unsigned divisors,
   division by one, and positive immediate/literal divisors.
   The table is generated with independent host integer arithmetic. */
#define NI __attribute__((noinline))
volatile unsigned fail_id;
static volatile unsigned n, d;
struct cell { unsigned n,d,q,r; };
static const struct cell vectors[] = {
#include "divmod-v416-vectors.h"
};
static unsigned NI quotient(void) { return n/d; }
static unsigned NI remainder(void) { return n%d; }
static unsigned NI qone(void) { return n/1U; }
static unsigned NI rone(void) { return n%1U; }
static unsigned NI qsmall(void) { return n/3U; }
static unsigned NI rsmall(void) { return n%3U; }
static unsigned NI qliteral(void) { return n/01000003U; }
static unsigned NI rliteral(void) { return n%01000003U; }
static unsigned NI qhigh(void) { return n/0400000000001U; }
static unsigned NI rhigh(void) { return n%0400000000001U; }
int main(void)
{
    unsigned i;
    for(i=0;i<sizeof(vectors)/sizeof(vectors[0]);++i) {
        n=vectors[i].n; d=vectors[i].d;
        fail_id=i+1;
        if(quotient()!=vectors[i].q || remainder()!=vectors[i].r)
            return 1;
        if(d==1 && (qone()!=vectors[i].q || rone()!=vectors[i].r))
            return 1;
        if(d==3 && (qsmall()!=vectors[i].q || rsmall()!=vectors[i].r))
            return 1;
        if(d==01000003U &&
           (qliteral()!=vectors[i].q || rliteral()!=vectors[i].r))
            return 1;
        if(d==0400000000001U &&
           (qhigh()!=vectors[i].q || rhigh()!=vectors[i].r))
            return 1;
    }
    fail_id=0;
    return 0;
}
