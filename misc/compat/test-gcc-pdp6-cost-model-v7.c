/* Host-only test of the cost model included by GCC.  The carry
 * witness uses the independent Type 166 arithmetic reference. */
#include <stdint.h>
#include <stdio.h>
#include "pdp6-divide-price-v1.h"
#include "pdp6-cost-model-v7.h"

int main(void)
{
    uint64_t y,x,low,state=166;
    unsigned int j,expected,actual;
    int index,ind,kind;
    static const enum pdp6_core_request_v7 request[]={
        PDP6_READ_WORD_V7,PDP6_READ_BINARY_V7,PDP6_WRITE_WORD_V7};
    for (y=0;y<=0777777;++y) {
        /* An input with the opposite bits above the least
         * significant set bit realizes the full remaining carry. */
        low=y&(-y);
        x=((~y)&PDP6_DIV_MASK)|low;
        expected=pdp6_div_carry(y,x);
        actual=pdp6_known_half_carry_max_v7((unsigned long)y);
        if (expected!=actual) return 1;
        for (j=0;j<4;++j) {
            state^=state<<13;state^=state>>7;state^=state<<17;
            if (pdp6_div_carry(y,state&PDP6_DIV_MASK)>actual) return 2;
        }
    }
    /* Include every integer index-delay value, not just the
     * reachable carry sequence. Python checks the memory schedule
     * against the independently validated host reference. */
    for (index=0;index<=1350;++index)
        for (ind=0;ind<3;++ind)
            for (kind=0;kind<3;++kind)
                printf("%d\t%d\t%d\t%d\n",index,ind,kind,
                       pdp6_core_extra_v7(index,(enum pdp6_indirect_v7)ind,
                                          request[kind]));
    return 0;
}
