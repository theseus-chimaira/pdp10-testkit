/* Execute the original wide identity fixture, including the unsigned
 * type selected for its out-of-signed-range hexadecimal LL literal. */
#include "../../codegen/kcc-ported/dimode-wide-identity.c"

static volatile S s;
static volatile U u;

int main(void)
{
    s = -68719476737LL;
    if (sd35(s) != -2 || sd36(s) != -1 || sd70(s) != 1)
        return 1;
    s = 68719476737LL;
    if (sd35(s) != 2 || sd36(s) != 1 || sd70(s) != 0)
        return 2;
    u = 2361183241434822606847ULL;
    if (ud35(u) != 68719476735ULL || um35(u) != 34359738367ULL)
        return 3;
    if (and35(u) != 34359738368ULL || or35(u) != u ||
        xor35(u) != 2361183241400462868479ULL)
        return 4;
    u = 68719476737ULL;
    if (and35(u) != 0 || or35(u) != 103079215105ULL ||
        xor35(u) != 103079215105ULL)
        return 5;
    return 0;
}
