/* Write real KPCODED records for the independent KOPT block contract. */
#include "cckpcode.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv)
{
    struct kpcode_header h = { TGCPU_PDP6, TGARCH_PDP6, 0, ASM_GAS,
                               KPCODE_CF_OPTOBJ };
    INT module[3] = { 0, 1, 0x78000000L };
    INT zero = 0;
    PCODE p;
    int i, n, mask;
    FILE *fp;

    if (argc != 3) return 2;
    n = atoi(argv[2]);
    fp = fopen(argv[1], "wb");
    if (!fp) return 2;
    if (kpcode_write_header(fp, &h) ||
        kpcode_write_record(fp, KPCODE_REC_MODULE_BEGIN, module, 3) ||
        kpcode_write_record(fp, KPCODE_REC_FLUSH_BEGIN, NULL, 0))
        return 2;
    for (i = 0; i < n; ++i) {
        memset(&p, 0, sizeof(p));
        mask = 0;
        if (i == 0 || i == 1) mask = 1;
        if (i == 63 || i == 64) mask = 2;
        if (i == 127 || i == 128) mask = 3;
        if (i == 254 || i == 255) mask = 4;
        if (i == 100) {
            p.Pop = P_CAI + POF_ISSKIP + POS_SKPE;
            p.Ptype = PTA_RCONST;
            p.Preg = 2;
        }
        if (i == 101 || i == 102) mask = 5;
        if (mask) {
            p.Pop = P_TLZ;
            p.Ptype = PTA_RCONST;
            if (i == 101) p.Ptype |= PTF_SKIPPED;
            p.Preg = 1;
            p.Pvalue = mask;
        }
        if (kpcode_write_pcode(fp, &p, 0)) return 2;
    }
    if (kpcode_write_record(fp, KPCODE_REC_FLUSH_END, NULL, 0) ||
        kpcode_write_record(fp, KPCODE_REC_MODULE_END, &zero, 1))
        return 2;
    return fclose(fp) != 0;
}
