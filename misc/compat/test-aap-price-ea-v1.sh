#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-ea-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-ea-v1.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v1"
"$work/check-v1" > "$work/price-ea-v1.tsv"
diff -u "$root/manifests/PDP6-EA-PRICE-20261203-V1.tsv" "$work/price-ea-v1.tsv"
python3 "$root/tools/derive-pdp6-ea-price-v1.py" "$work/price-ea-v1.tsv"
printf 'PDP-6 static effective address v1: PASS\n'
