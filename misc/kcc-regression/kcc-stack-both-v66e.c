/* Exercise actual KGEN dead-stack-store handling and the final KOPT. */
#include "cckpcode.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

extern PCODE *test_newcode_v65k(int, int, int);
extern void killstack(void), outinit(void), outdone(int), outstr(char *);

static void ins(int op, int reg, int type, INT value)
{
    PCODE *p = test_newcode_v65k(type, op, reg);
    p->Pptr = NULL;
    p->Pindex = 0;
    p->Pvalue = value;
    if (type == PTA_MINDEXED)
        p->Pindex = R_SP;
    if (type == PTA_REGIS)
        p->Pr2 = (int)value;
}

int main(int argc, char **argv)
{
    static const int ops[] = {P_ADD, P_SUB, P_AND, P_IOR, P_XOR, P_IMUL};
    static const int results[] = {8, 2, 1, 7, 6, 15};
    int test, op, expect;
    char check[100];

    assert(argc == 4);
    test = atoi(argv[2]);
    assert(test >= 0 && test < 8);
    optobj = atoi(argv[3]);
    out = fopen(argv[1], "wb");
    assert(out);
    tgcpu = TGCPU_PDP6;
    tgarch = TGARCH_PDP6;
    asmdialect = ASM_GAS;
    longidents = 1;
    strcpy(inpfname, "stack-both-v66e");
    codefnreset();
    outinit();

    /* Reserve a local stack word without exposing an escaping address.
    ** The incoming value and the older store are both in the real ring. */
    outstr("\t.globl main\nmain:\n\tPUSH 17,0\n");
    ins(P_MOVE, 2, PTV_IMMED, 3);
    ins(P_MOVEM, 2, PTA_MINDEXED, 0);
    ins(P_MOVE, 1, PTV_IMMED, 5);
    op = test < 6 ? ops[test] : P_ADD;
    expect = test < 6 ? results[test] : 8;
    ins(op+POF_BOTH, 1, PTA_MINDEXED, 0);
    if (test == 6) {
        /* Later memory read makes the write live within the function. */
        ins(P_MOVE, 3, PTA_MINDEXED, 0);
        ins(P_ADD, 1, PTA_REGIS, 3);
        expect = 16;
    } else if (test == 7) {
        /* A second update needs the first memory value, even when the
        ** final stack write is dead. */
        ins(P_MOVE, 1, PTV_IMMED, 2);
        ins(P_ADD+POF_BOTH, 1, PTA_MINDEXED, 0);
        expect = 10;
    }
    if (optobj)
        killstack();
    flushcode();
    outstr("\tSUB 17,[1,,1]\n");
    sprintf(check,"\tCAIE 1,0%o\n\tJRST failed\n",expect);
    outstr(check);
    outstr("\tSETZ 1,\n\tPOPJ 17,\nfailed:\n\tMOVEI 1,1\n\tPOPJ 17,\n"
           "\t.bss\n\t.globl __test_exit\n__test_exit:\n\t.block 1\n");
    outdone(0);
    assert(fclose(out) == 0);
    return 0;
}
