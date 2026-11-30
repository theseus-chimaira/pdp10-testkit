/* Real KPCODED writer for final TRNA removal and skip-boundary controls. */
#include "cckpcode.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

static FILE *outfp;

static void rec(unsigned kind, INT *words, unsigned n)
{
    assert(kpcode_write_record(outfp, kind, words, n) == 0);
}

static void text(char *s)
{
    INT w[128];
    unsigned i, n = (unsigned)strlen(s);
    assert(n < 4 * 127);
    memset(w, 0, sizeof(w));
    w[0] = n;
    for (i = 0; i < n; ++i)
        w[1+i/4] |= (INT)(unsigned char)s[i] << (24-8*(i%4));
    rec(KPCODE_REC_TEXT, w, 1+(n+3)/4);
}

static void ins(int op, int ac, int type, INT operand)
{
    PCODE p;
    memset(&p, 0, sizeof(p));
    p.Pop = op;
    p.Preg = ac;
    p.Ptype = type;
    p.Pvalue = operand;
    if ((type & PTF_ADRMODE) == PTA_REGIS) p.Pr2 = (int)operand;
    assert(kpcode_write_pcode(outfp, &p, 0) == 0);
}

int main(int argc, char **argv)
{
    struct kpcode_header h = { TGCPU_PDP6, TGARCH_PDP6, 1, ASM_GAS, 0 };
    INT module[3] = { 0, 1, 0x78000000L }, zero = 0;
    int test, optimize, i;
    assert(argc == 4);
    test = atoi(argv[2]);
    optimize = atoi(argv[3]);
    outfp = fopen(argv[1], "wb");
    assert(outfp);
    if (optimize) h.compile_flags = KPCODE_CF_OPTOBJ;
    assert(kpcode_write_header(outfp, &h) == 0);
    rec(KPCODE_REC_MODULE_BEGIN, module, 3);
    text("\t.globl main\nmain:\n\tMOVEI 1,1\n\tSETZ 2,\n");
    if (test == 8)
        text("\tMOVEI 4,1\n\tMOVEI 5,1\n\tSETZ 6,\n");
    if (test == 4 || test == 5)
        text("\tSETZ 1,\n\tCAIE 2,0\n");
    if (optimize)
        rec(test >= 6 ? KPCODE_REC_STREAM_BEGIN_V65L : KPCODE_REC_FLUSH_BEGIN,
            NULL, 0);

    if (test == 3 || test == 9) {
        ins(P_SETZ, 1, PTA_ONEREG, 0);
        ins(P_CAI+POF_ISSKIP+POS_SKPE, 2, PTA_RCONST, 0);
    } else if (test != 4 && test != 5) {
        ins(P_SETZ, 3, PTA_ONEREG, 0);
    }
    /* A deleted slot must not hide an incoming skip or consume one. */
    ins(P_NOP, 0, 0, 0);
    if (test == 6 || test == 7)
        for (i = 2; i < (test == 6 ? 255 : 254); ++i)
            ins(P_NOP, 0, 0, 0);
    ins(P_TRN+POF_ISSKIP+POS_SKPA, 0,
        PTA_ONEREG | ((test == 3 || test == 4) ? PTF_SKIPPED : 0), 0);
    if (test == 1)
        ins(P_JRST, 0, PTA_MINDEXED | PTF_SKIPPED, 0);
    else if (test == 2 || test == 7)
        ins(P_SKIP+POF_ISSKIP+POS_SKPA, 1, PTA_REGIS | PTF_SKIPPED, 1);
    else if (test == 8)
        /* On PDP-6, only the first word of the expanded DMOVE is skipped. */
        ins(P_DMOVE, 3, PTA_REGIS | PTF_SKIPPED, 5);
    else
        ins(P_POPJ, R_SP, PTA_ONEREG | (test == 10 ? 0 : PTF_SKIPPED), 0);
    if (test == 3 || test == 4 || test == 5 || test == 9)
        ins(P_MOVE, 1, PTV_IMMED, 1); /* executed only on incorrect removal */
    else if (test == 8)
        ins(P_MOVE, 1, PTA_REGIS, 4); /* second expanded MOVE must execute */
    else
        ins(P_SETZ, 1, PTA_ONEREG | ((test == 2 || test == 7) ? PTF_SKIPPED : 0), 0);
    ins(P_POPJ, R_SP, PTA_ONEREG, 0);
    if (optimize) rec(KPCODE_REC_FLUSH_END, NULL, 0);
    text("\t.bss\n\t.globl __test_exit\n__test_exit:\n\t.block 1\n");
    rec(KPCODE_REC_MODULE_END, &zero, 1);
    assert(fclose(outfp) == 0);
    return 0;
}
