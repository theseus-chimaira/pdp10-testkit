/* Exercise actual producer finalization, not a stand-alone reimplementation. */
#include "cckpcode.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

extern void flushcode(void), codefnreset(void);
extern void outinit(void), outdone(int), outstr(char *), outlab(SYMBOL *);
extern PCODE *test_newcode_v65k(int, int, int);

static SYMBOL target;

static void ins(int op, int reg, int type, INT value)
{
    PCODE *p = test_newcode_v65k(type, op, reg);
    p->Pvalue = value;
    if (type == PTA_REGIS) p->Pr2 = (int)value;
}

static void branch(void)
{
    PCODE *p = test_newcode_v65k(PTA_MINDEXED, P_JRST, 0);
    p->Pptr = &target;
    p->Poffset = 0;
    p->Pindex = 0;
    ++target.Svalue;
}

int main(int argc, char **argv)
{
    int test, expect = 6;
    char check[240];
    assert(argc == 4);
    test = atoi(argv[2]);
    optobj = atoi(argv[3]);
    out = fopen(argv[1], "wb");
    assert(out);
    tgcpu = TGCPU_PDP6;
    tgarch = TGARCH_PDP6;
    asmdialect = ASM_GAS;
    longidents = 1;
    strcpy(inpfname, "cleanup-v65n");
    memset(&target, 0, sizeof(target));
    target.Sclass = SC_ILABEL;
    strcpy(target.Sname, "$123");
    codefnreset();
    outinit();
    outstr("\t.globl main\nmain:\n\tMOVEI 1,5\n\tMOVEI 2,6\n\tSETZ 3,\n\tSETZ 4,\n");

    switch (test) {
    case 0: case 1: case 2:
        /* The old CAM-to-SUB fold destroys the compared value. */
        ins(P_ADD, 1, PTV_IMMED, 1);
        if (test == 2) ins(P_MOVE, 3, PTA_REGIS, 1);
        ins(P_CAM+POF_ISSKIP+(test == 1 ? POS_SKPE : POS_SKPN),
            1, PTA_REGIS, 2);
        branch();
        break;
    case 3:
        ins(P_ADD, 1, PTV_IMMED, 1);
        ins(P_MOVE, 3, PTA_REGIS, 3);
        branch();
        break;
    case 4:
        ins(P_SUB, 1, PTV_IMMED, 1);
        ins(P_XOR, 3, PTV_IMMED, 0);
        branch();
        expect = 4;
        break;
    case 5:
        ins(P_CAI+POF_ISSKIP+POS_SKPE, 1, PTA_RCONST, 0);
        branch();
        expect = 5;
        break;
    case 6:
        ins(P_SKIP+POF_ISSKIP+POS_SKPN, 1, PTA_REGIS, 1);
        branch();
        expect = 5;
        break;
    case 7:
        ins(P_AOS+POF_ISSKIP+POS_SKPE, 1, PTA_REGIS, 1);
        branch();
        break;
    case 8:
        ins(P_SOS+POF_ISSKIP+POS_SKPE, 1, PTA_REGIS, 1);
        branch();
        expect = 4;
        break;
    case 9:
        /* The identity occupies a physical skip slot. The jump must
        ** execute; removing the identity would skip the jump instead. */
        ins(P_CAI+POF_ISSKIP+POS_SKPE, 3, PTA_RCONST, 0);
        ins(P_MOVE, 3, PTA_REGIS, 3);
        branch();
        expect = 5;
        break;
    case 10:
        /* No branch fusion across an explicit semantic boundary. */
        ins(P_ADD, 1, PTV_IMMED, 1);
        flushcode();
        branch();
        break;
    default:
        return 2;
    }
    flushcode();
    /* Verify the condition as well as the surviving accumulator. */
    outstr("\tMOVEI 4,1\n");
    outlab(&target);
    outstr(test == 1 || test == 6 ? "\tCAIE 4,1\n\tJRST failed\n" :
                                    "\tCAIE 4,0\n\tJRST failed\n");
    if (test == 2) outstr("\tCAIE 3,6\n\tJRST failed\n");
    sprintf(check, "\tCAIE 1,0%o\n\tJRST failed\n"
        "\tSETZ 1,\n\tPOPJ 17,\nfailed:\n\tMOVEI 1,1\n\tPOPJ 17,\n"
        "\t.bss\n\t.globl __test_exit\n__test_exit:\n\t.block 1\n", expect);
    outstr(check);
    outdone(0);
    assert(fclose(out) == 0);
    return 0;
}
