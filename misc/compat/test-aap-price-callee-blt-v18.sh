#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-callee-blt-v18.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-callee-blt-v18.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v18"
"$work/check-v18" > "$work/callee-blt-v18.tsv"
cmp "$root/manifests/PDP6-CALLEE-BLT-PRICE-20261203-V1.tsv" "$work/callee-blt-v18.tsv"
python3 "$root/tools/derive-pdp6-callee-blt-price-v18.py" "$work/callee-blt-v18.tsv"
printf 'PDP-6 callee-save BLT v18: PASS\n'
