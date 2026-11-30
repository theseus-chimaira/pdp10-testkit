/* Execute the original codegen bodies with independent observable
 * callees and live caller arguments. Test both BLT and scalar saves. */
#include "../../codegen/kcc-ported/preserved-blt.c"

static volatile int observed;
static volatile int calls;

int sink4(int a, int b, int c, int d)
{
    observed = a + 3*b + 5*c + 7*d;
    ++calls;
    return observed;
}

void usep(int *p)
{
    *p = 19;
    ++calls;
}

static int across_calls(int a, int b, int c, int d)
{
    int result;

    result = keep4(a, b, c, d);
    if (result != 2*(a+b+c+d)+10 ||
        observed != a+3*b+5*c+7*d || calls != 1)
        return 1;
    result = keep3(a, b, c);
    if (result != 2*(a+b+c)+6 ||
        observed != a+3*b+5*c || calls != 2)
        return 2;
    result = keep4_auto(a, b, c, d);
    if (result != a+b+c+d+19 ||
        observed != a+3*b+5*c+7*d || calls != 4)
        return 3;
    return 0;
}

int main(void)
{
    return across_calls(2, -3, 5, 11);
}
