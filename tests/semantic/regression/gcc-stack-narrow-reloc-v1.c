#include "insns.h"
volatile int fail_id;
static int target = 1234;
struct rec {
    int *p;
    char lead;
    char7 bytes[7];
    char7 tail;
    int *q;
};
static struct rec g = { &target, 23, {1,2,3,4,5,6,7}, 29, &target };
static char7 *volatile r = &g.bytes[6];
int main(void)
{
    fail_id = 1;
    if(g.p != &target || g.q != &target || *g.p != 1234) return 1;
    fail_id = 2;
    if(g.lead != 23 || g.tail != 29 || g.bytes[0] != 1 || g.bytes[6] != 7) return 2;
    fail_id = 3;
    if(*r != 7) return 3;
    *r = 19;
    if(g.bytes[6] != 19 || g.tail != 29 || g.q != &target) return 3;
    fail_id = 0;
    return 0;
}
