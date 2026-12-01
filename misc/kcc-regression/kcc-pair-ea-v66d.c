/* Finalized pair-load and pair-store streams. No allocator assumptions. */
#include "cckpcode.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc, char **argv)
{
    struct kpcode_header h;
    INT module[3] = {0, 1, 0x78000000L};
    INT zero = 0;
    PCODE p;
    FILE *fp;
    int i, test;
    if (argc != 5) return 2;
    h.target_cpu = atoi(argv[2]);
    h.target_arch = h.target_cpu == TGCPU_PDP6 ? TGARCH_PDP6 :
             h.target_cpu == TGCPU_KA ? TGARCH_KA :
             h.target_cpu == TGCPU_KI ? TGARCH_KI : TGARCH_KS;
    h.target_flags = h.target_cpu >= TGCPU_KI ? KPCODE_TF_DMOVX : 0;
    h.asm_dialect = ASM_GAS;
    h.compile_flags = atoi(argv[3]) ? KPCODE_CF_OPTOBJ : 0;
    test = atoi(argv[4]);
    fp = fopen(argv[1], "wb");
    if (!fp) return 2;
    if (kpcode_write_header(fp,&h) ||
        kpcode_write_record(fp,KPCODE_REC_MODULE_BEGIN,module,3) ||
        (h.compile_flags && kpcode_write_record(fp,KPCODE_REC_FLUSH_BEGIN,NULL,0)))
        return 2;
    for (i=0;i<2;++i) {
        memset(&p,0,sizeof(p));
        /* Cases 0..2 are the same arbitrary-index pair with distinct
         * alias hazards. 3..5 are safe absolute/stack/register controls.
         * Case 6 changes the address index on the first scalar load.
         * Case 7 uses an arbitrary index known only at execution time
         * to point at ordinary memory. */
        p.Pop = test==2 ? P_MOVEM : P_MOVE;
        p.Ptype = PTA_MINDEXED;
        p.Preg = test==1 ? 3-i : 2+i;
        p.Pindex = 5;
        p.Poffset = test==1 ? 1-i : i;
        if (test==3) {
            p.Pindex = 0;
            p.Poffset = 03000+i;
        } else if (test==4) {
            p.Pindex = R_SP;
            p.Poffset = -1+i;
        } else if (test==5) {
            p.Ptype = PTA_REGIS;
            p.Pr2 = 6+i;
        } else if (test==6)
            p.Pindex = 2;
        if (kpcode_write_pcode(fp,&p,0)) return 2;
    }
    if ((h.compile_flags && kpcode_write_record(fp,KPCODE_REC_FLUSH_END,NULL,0)) ||
        kpcode_write_record(fp,KPCODE_REC_MODULE_END,&zero,1))
        return 2;
    return fclose(fp)!=0;
}
