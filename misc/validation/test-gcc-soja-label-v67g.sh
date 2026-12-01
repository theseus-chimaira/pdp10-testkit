#!/bin/sh
# A fall-through SOJA must release its label, never its source AC.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd -P)
: "${TMPDIR:=$HOME/tmp}"
: "${PDP10_PREFIX:=$HOME/cross}"
: "${PDP10_GCC:=$PDP10_PREFIX/bin/pdp10-dec-none-gcc}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/gcc-soja-label-v67g.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
for cpu in pdp6 ka10 ki10 ks10; do
    for opt in Os O2; do
        "$PDP10_GCC" -std=gnu99 "-$opt" "-march=$cpu" "-mcpu=$cpu" \
            -ffreestanding -fno-strict-aliasing -funsigned-char -S \
            "$root/tests/validation/gcc-soja-label-v67g/cindfiles.c" -o "$work/$cpu-$opt.s"
        "$PDP10_PREFIX/bin/das" -F -C -O "$work/$cpu-$opt.dobj" "$work/$cpu-$opt.s"
        echo "PASS: $cpu -$opt compile and assemble"
    done
done
