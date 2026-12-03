#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-word-v2.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-word-v2.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v2"
"$work/check-v2" > "$work/price-word-v2.tsv"
diff -u "$root/manifests/PDP6-WORD-PRICE-20261203-V1.tsv" "$work/price-word-v2.tsv"
python3 "$root/tools/derive-pdp6-word-price-v1.py" --extended "$work/price-word-v2.tsv"
printf 'PDP-6 static ordinary word v2: PASS\n'
