#!/bin/sh
# Exercise the real peephole operand comparator with the storage
# populated as code9 does. The v2 control stores host binary64.
set -eu
: "${KCC_SOURCE:=$HOME/git/kcc}"
: "${TMPDIR:=$HOME/tmp}"
HOSTCC=${HOSTCC:-cc}
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/kcc-df-split-cse-v62b.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
cat > "$work/test.c" <<'CEOF'
#include "cckpcode.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern int sameaddr(PCODE *, PCODE *, INT);

void int_error(char *fmt, ...)
{
    fprintf(stderr, "unexpected internal error: %s\n", fmt);
    exit(3);
}
void error(char *fmt, ...)
{
    fprintf(stderr, "unexpected range error: %s\n", fmt);
    exit(4);
}

static void load(PCODE *p, double d)
{
    memset(p, 0, sizeof(*p));
    p->Pop = P_MOVE;
    p->Preg = 1;
#if KPCODE_VERSION < 3
    p->Pdouble = d;
#else
    host_pdp10_double_words(d, (unsigned INT *)&p->Pdouble1,
                           (unsigned INT *)&p->Pdouble2);
#endif
}

int main(void)
{
    PCODE a, b;
    int failures = 0;
    load(&a, 0x1.0000000000001p0);
    load(&b, 0x1.0000000000002p0);
    a.Ptype = b.Ptype = PTA_DCONST1;
    if (!sameaddr(&a, &b, 0)) {
        puts("same high word not recognized");
        ++failures;
    }
    a.Ptype = b.Ptype = PTA_DCONST2;
    if (sameaddr(&a, &b, 0)) {
        puts("different low words incorrectly equated");
        ++failures;
    }
    load(&b, 0x1.0000000000001p1);
    a.Ptype = b.Ptype = PTA_DCONST2;
    if (!sameaddr(&a, &b, 0)) ++failures;
    a.Ptype = b.Ptype = PTA_DCONST;
    if (sameaddr(&a, &b, 0)) ++failures;
    load(&b, 0x1.0000000000001p0);
    b.Ptype = PTA_DCONST;
    if (!sameaddr(&a, &b, 0)) ++failures;
    if (failures) return 1;
    puts("D-format split-word CSE: PASS");
    return 0;
}
CEOF
"$HOSTCC" -std=c99 -funsigned-char -ffunction-sections -fdata-sections \
    -I"$KCC_SOURCE" "$work/test.c" "$KCC_SOURCE/cccse.c" \
    "$KCC_SOURCE/ccoututil.c" -Wl,--gc-sections -o "$work/test"
"$work/test"
