/* Exercise actual producer and final consumer return-liveness contract. */
#include "cckpcode.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

extern void flushcode(void), codefnreset(void), dropinstr(PCODE *);
extern void outinit(void), outdone(int), outstr(char *);
extern PCODE *test_newcode_v65k(int, int, int);

static PCODE *ins(int op, int reg, int type, INT value)
{
    PCODE *p = test_newcode_v65k(type, op, reg);
    p->Pptr = NULL;
    p->Pindex = 0;
    p->Pvalue = value;
    if ((type & PTF_ADRMODE) == PTA_REGIS) p->Pr2 = (int)value;
    return p;
}

static void ret(int words)
{
#if KPCODE_VERSION >= 26
    if (words) {
        codereturn_v65q(words);
        return;
    }
#endif
    code5(P_POPJ, VR_SP);
}

int main(int argc, char **argv)
{
    int test, expect = 5, check2 = 0, words = 1, reg = 2, i;
    char check[256];

    assert(argc == 4);
    test = atoi(argv[2]);
    optobj = atoi(argv[3]);
    out = fopen(argv[1], "wb");
    assert(out);
    tgcpu = TGCPU_PDP6;
    tgarch = TGARCH_PDP6;
    asmdialect = ASM_GAS;
    longidents = 1;
    strcpy(inpfname, "return-live-v65q");
    codefnreset();
    outinit();
    outstr("\t.globl main\nmain:\n\tMOVEI 1,3\n\tMOVEI 2,3\n"
           "\tMOVEI 3,2\n\tSETZ 4,\n\tMOVEI 10,5\n"
           "\tPUSHJ 17,probe\n");
    if (test == 2 || test == 4) check2 = 5;
    if (test == 1 || test == 7) expect = 8;
    if (test == 5 || test == 6 || test == 8) expect = 10;
    if (test == 10 || test == 11) expect = 7;
    sprintf(check, "\tCAIE 1,0%o\n\tJRST failed\n", expect);
    outstr(check);
    if (check2) outstr("\tCAIE 2,5\n\tJRST failed\n");
    if (test == 15) outstr("\tCAIE 2,3\n\tJRST failed\n");
    outstr("\tCAIE 10,5\n\tJRST failed\n\tSETZ 1,\n\tPOPJ 17,\n"
           "failed:\n\tMOVEI 1,1\n\tPOPJ 17,\nprobe:\n");

    if (test == 3) {
        /* Restore the caller's AC10 from a changed internal value. */
        outstr("\tMOVEI 10,3\n");
        reg = 010;
    }
    if (test == 2) words = 2;
    if (test == 4 || test == 11) words = 0;
    if (test == 15) {
        words = 2;
        reg = 3;
    }
    if (test == 12 || test == 13)
        for (i = 0; i < (test == 12 ? 70 : 255); ++i)
            ins(P_MOVE, 7, PTA_REGIS, 7);

    if (test == 9) {
        ins(P_MOVE, 2, PTV_IMMED, 5);
        ins(P_ADD, 3, PTA_REGIS, 2);
        ins(P_CAI+POF_ISSKIP+POS_SKPE, 4, PTA_RCONST, 0);
        ret(1); /* skipped: AC2 is still live on the fall-through path */
        ins(P_MOVE, 1, PTA_REGIS, 2);
    } else if (test == 10 || test == 11) {
        ins(P_MOVE, 2, PTV_IMMED, 5);
        ins(P_ADD, 3, PTA_REGIS, 2);
        ins(P_MOVE, 1, PTA_REGIS, 3);
    } else {
        ins(P_MOVE, reg, PTV_IMMED, 5);
        if (test == 1) ins(P_ADD, reg, PTV_IMMED, 3);
        if (test == 5) ins(P_ADD, reg, PTA_REGIS, reg);
        if (test == 6) ins(P_ADD, reg, PTA_RCONST, reg);
        if (test == 7) ins(P_ADD, reg, PTA_REGIS, 1);
        if (test == 8) ins(P_ADD, reg, PTA_MINDEXED, 0)->Pindex = 3;
        if (test == 14) dropinstr(ins(P_MOVE, 7, PTA_REGIS, 7));
        ins(P_MOVE, 1, PTA_REGIS, reg);
    }
    ret(words);
    flushcode();
    outstr("\t.bss\n\t.globl __test_exit\n__test_exit:\n\t.block 1\n");
    outdone(0);
    assert(fclose(out) == 0);
    return 0;
}
