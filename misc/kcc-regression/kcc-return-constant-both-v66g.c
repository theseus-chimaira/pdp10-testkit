/* Exercise both-result retargeting through the real PCODE stream.
 * In particular, indexed E may name an accumulator. */
#include "cckpcode.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

extern void flushcode(void), codefnreset(void);
extern void outinit(void), outdone(int), outstr(char *);
extern PCODE *test_newcode_v65k(int, int, int);

static PCODE *ins(int op, int reg, int type, INT value)
{
    PCODE *p = test_newcode_v65k(type, op, reg);
    p->Pptr = NULL;
    p->Pindex = 0;
    p->Pvalue = value;
    if (type == PTA_REGIS) p->Pr2 = (int)value;
    return p;
}

static void check(int ac, int val)
{
    char line[128];
    if (val == -1)
        sprintf(line, "\tCAME %o,[0777777777777]\n\tJRST failed\n", ac);
    else
        sprintf(line, "\tCAIE %o,%o\n\tJRST failed\n", ac, val);
    outstr(line);
}

int main(int argc, char **argv)
{
    int t, words, ones, index, ea, result;
    char line[128];
    assert(argc == 4);
    t = atoi(argv[2]);
    optobj = atoi(argv[3]);
    out = fopen(argv[1], "wb");
    assert(out);
    tgcpu = TGCPU_PDP6;
    tgarch = TGARCH_PDP6;
    asmdialect = ASM_GAS;
    longidents = 1;
    strcpy(inpfname, "return-both-v66g");
    codefnreset();
    outinit();
    outstr("\t.globl main\nmain:\n");
    if (t < 6) {
        result = t % 2;
        words = t < 2 ? 1 : t < 4 ? 2 : 0;
        sprintf(line, "\tMOVEI 1,%o\n\tMOVEI 2,7\n\tPUSHJ 17,probe\n", 1-result);
        outstr(line);
        check(1, result);
        if (words != 1) check(2, 1-result);
    } else {
        /* Cases 6-13: both constants, E in AC1/AC2/AC3, or
         * E computed through the very AC which is being replaced. */
        ones = (t-6) % 2;
        ea = t < 8 ? 1 : t < 10 ? 2 : 3;
        index = t < 12 ? 1 : 2;
        words = t >= 14 ? 2 : 1;
        result = ones ? -1 : 0;
        sprintf(line, "\tMOVEI 1,%o\n\tMOVEI 2,%o\n\tMOVEI 3,5\n\tPUSHJ 17,probe\n",
                index == 1 ? ea : 7, index == 2 ? ea : 7);
        outstr(line);
        check(1, result);
        check(3, ea == 3 ? result : 5);
        if (words == 2) check(2, result);
    }
    outstr("\tSETZ 1,\n\tPOPJ 17,\nfailed:\n\tMOVEI 1,1\n\tPOPJ 17,\nprobe:\n");
    if (t < 6) {
        ins(P_MOVE,2,PTA_REGIS,1);
        ins(P_TRN+POF_ISSKIP+POS_SKPE,2,PTA_RCONST,1);
        ins(P_TDZ+POF_ISSKIP+POS_SKPA,1,PTA_REGIS,1);
        ins(P_MOVE,1,PTV_IMMED,1);
    } else {
        ins((ones ? P_SETO : P_SETZ)+POF_BOTH,2,PTA_MINDEXED,0)->Pindex = index;
        ins(P_SETM,1,PTA_REGIS,2);
    }
    if (words) codereturn_v65q(words);
    else code5(P_POPJ,VR_SP);
    flushcode();
    outstr("\t.bss\n\t.globl __test_exit\n__test_exit:\n\t.block 1\n");
    outdone(0);
    assert(fclose(out)==0);
    return 0;
}
