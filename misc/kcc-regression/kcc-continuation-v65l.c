/* Produce real overflow drains, a capacity cutoff, and hard barriers. */
#include "cckpcode.h"
#include <assert.h>
#include <stdint.h>
#include <string.h>

extern void flushcode(void), codefnreset(void), dropinstr(PCODE *);
extern void outinit(void), outdone(int), outstr(char *);
extern PCODE *test_newcode_v65k(int, int, int);

static void tlz(int mask)
{
    test_newcode_v65k(PTA_RCONST, P_TLZ, 1)->Pvalue = mask;
}

int main(int argc, char **argv)
{
    int i, mask;
    PCODE *p;
    assert(argc == 2);
    out = fopen(argv[1], "wb");
    assert(out != NULL);
    optobj = 1;
    tgcpu = TGCPU_PDP6;
    tgarch = TGARCH_PDP6;
    asmdialect = ASM_GAS;
    longidents = 1;
    strcpy(inpfname, "continuation-v65l");
    codefnreset();
    outinit();
    outstr("\t.globl main\nmain:\n\tSETO 1,\n\tSETZ 2,\n");

    for (i = 0; i < 520; ++i) {
        mask = 0;
        if (i == 19 || i == 20) mask = 01;
        if (i == 39 || i == 40) mask = 02;
        if (i == 63 || i == 64) mask = 04;
        if (i == 127 || i == 128) mask = 010;
        if (i == 256 || i == 257) mask = 020;
        if (i == 499 || i == 500) mask = 040;
        if (i == 511 || i == 512) mask = 0100;
        if (i == 255) {
            p = test_newcode_v65k(PTA_RCONST,
                P_CAI+POF_ISSKIP+POS_SKPE, 2);
            p->Pvalue = 0;
        } else if (mask) {
            tlz(mask);
        } else {
            p = test_newcode_v65k(PTA_MINDEXED, P_NOP, 0);
            /* Deleted operands need not retain live symbol storage. */
            p->Pptr = (SYMBOL *)(uintptr_t)1;
        }
    }
    flushcode();
    tlz(0200);
    flushcode();                 /* e.g. a volatile-access barrier */
    tlz(0200);
    flushcode();

    if (MAXCODE == 16) {
        /* Reserve one new instruction after an overflow that emptied
        ** the ring. Dropping it leaves only an open streaming region. */
        for (i = 0; i < MAXCODE-2; ++i)
            test_newcode_v65k(PTA_RCONST, P_NOP, 0);
        p = test_newcode_v65k(PTA_REGIS, P_MOVE, 3);
        p->Pr2 = 4;
        dropinstr(p);
        assert(mincode == maxcode);
        flushcode();             /* must still close the streaming region */
    }

    /* All low eight bits of the left half must be cleared. The first
    ** mask 020 is skipped, so its following copy must remain. */
    outstr("\tCAME 1,[0777400777777]\n\tJRST failed\n"
           "\tSETZ 1,\n\tPOPJ 17,\nfailed:\n\tMOVEI 1,1\n"
           "\tPOPJ 17,\n\t.bss\n\t.globl __test_exit\n"
           "__test_exit:\n\t.block 1\n");
    outdone(0);
    assert(fclose(out) == 0);
    return 0;
}
