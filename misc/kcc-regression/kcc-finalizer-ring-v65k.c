/* Expose the actual static producer entry point to the host fixture. */
#include "cccode.c"

PCODE *test_newcode_v65k(int type, int op, int reg)
{
    return newcode(type, op, reg);
}
