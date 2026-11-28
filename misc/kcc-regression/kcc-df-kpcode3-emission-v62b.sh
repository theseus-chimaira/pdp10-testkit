#!/bin/sh
# Replay independent exact D-format words through the actual KOPT.
set -eu
: "${KCC_SOURCE:=$HOME/git/kcc}"
: "${TMPDIR:=$HOME/tmp}"
HOSTCC=${HOSTCC:-cc}
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd -P)
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/kcc-df-kpcode3-emission-v62b.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
cat > "$work/write.c" <<'CEOF'
#include "cckpcode.h"
#include <stdio.h>
#include <string.h>

int main(void)
{
    struct kpcode_header h={TGCPU_KI,TGARCH_KI,
        1|KPCODE_TF_DMOVX|KPCODE_TF_ADJSP,ASM_GAS,KPCODE_CF_DELETE};
    INT begin[2]={0,0}, seg[2]={KPCODE_SEG_DATA,-1};
    INT data[4]={TS_DOUBLE,0,0201400000000ULL,1};
    INT end=0;
    PCODE p;
    FILE *fp=stdout;
    if (kpcode_write_header(fp,&h) ||
        kpcode_write_record(fp,KPCODE_REC_MODULE_BEGIN,begin,2) ||
        kpcode_write_record(fp,KPCODE_REC_SEGMENT,seg,2) ||
        kpcode_write_record(fp,KPCODE_REC_OUTFLT,data,4)) return 1;
    data[2]=0576377777777ULL; data[3]=0777777777777ULL;
    if (kpcode_write_record(fp,KPCODE_REC_OUTFLT,data,4)) return 1;
    seg[0]=KPCODE_SEG_CODE; seg[1]=1;
    if (kpcode_write_record(fp,KPCODE_REC_SEGMENT,seg,2)) return 1;
    memset(&p,0,sizeof(p));
    p.Ptype=PTA_DCONST; p.Pop=P_DMOVE; p.Preg=1;
    p.Pdouble1=0201400000000ULL; p.Pdouble2=1;
    if (kpcode_write_pcode(fp,&p,0)) return 1;
    p.Ptype=PTA_DCONST1; p.Pop=P_MOVE; p.Preg=3;
    p.Pdouble1=0576377777777ULL; p.Pdouble2=0777777777777ULL;
    if (kpcode_write_pcode(fp,&p,0)) return 1;
    p.Ptype=PTA_DCONST2; p.Preg=4;
    if (kpcode_write_pcode(fp,&p,0)) return 1;
    return kpcode_write_record(fp,KPCODE_REC_MODULE_END,&end,1)!=0;
}
CEOF
"$HOSTCC" -std=c99 -funsigned-char -I"$KCC_SOURCE" "$work/write.c" \
    "$KCC_SOURCE/cckpwrite.c" -o "$work/write"
(
    cd "$KCC_SOURCE"
    "$HOSTCC" -std=c99 -funsigned-char -O0 -DHOST_DAIMOS=1 -DHOST_UNIX=0 \
        -DKCC_PHASE_OPT=1 cckopt.c cckpread.c ccout.c ccoututil.c ccdata.c \
        ccerr.c ccasmb.c "$root/misc/kcc-regression/host-daimos-path-v1.c" \
        -o "$work/kopt"
)
"$work/write" > "$work/raw.kp3"
"$work/kopt" "$work/raw.kp3" -o "$work/raw.s"
python3 - "$work/raw.s" <<'PY'
import re,sys,pathlib
s=pathlib.Path(sys.argv[1]).read_text()
words=[int(x,8) for x in re.findall(r'(?im)^\s*\.word\s+([0-7]+)\s*$',s)]
assert words==[0o201400000000,1,0o576377777777,0o777777777777],s
for pattern in (r'(?im)^\s*DMOVE\s+1,\[0201400000000,1\]',
                r'(?im)^\s*MOVE\s+3,\[0576377777777\]',
                r'(?im)^\s*MOVE\s+4,\[0777777777777\]'):
    assert re.search(pattern,s),s
print("KPCODE6 exact double emission: PASS")
PY
