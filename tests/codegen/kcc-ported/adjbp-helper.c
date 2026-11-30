/* codegen-kcc-noopt-check: "legacy-noopt-v66g/adjbp-helper" */
/* codegen-kcc-opt-check: "adjbp-helper" */
/* codegen-kcc-policy-only: yes */
char *addvar(char *p, int n)
{
    return p + n;
}

char *subone(char *p)
{
    return p - 1;
}

char *addone(char *p)
{
    return p + 1;
}

#include "pdp10-types.h"
typedef pdp10_int6_t c6;
typedef pdp10_int7_t c7;
static c7 castsrc[2];

c6 *castaddone(void)
{
    c7 *p = castsrc;
    c6 *q;

    q = (c6 *)p;
    return q + 1;
}
