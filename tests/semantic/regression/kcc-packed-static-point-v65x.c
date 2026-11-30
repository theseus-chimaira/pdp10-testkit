/* Run the original tentative static object and its relocated pointer. */
#include "../../codegen/kcc-ported/gnu-packed-bitptr-static-compile-2.c"

int main(void)
{
    if (q[0] || q[1] || g.pre || g.post)
        return 1;
    g.pre = 025;
    g.post = 011;
    q[0] = 012345;
    q[1] = 065432;
    if (g.a[0] != 012345 || g.a[1] != 065432)
        return 2;
    if (g.pre != 025 || g.post != 011)
        return 3;
    g.a[0] = 0177777;
    return q[0] != 0177777 || q[1] != 065432;
}
