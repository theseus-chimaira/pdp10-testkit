#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-fp166-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-fp166-v1.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v1"
"$work/check-v1" > "$work/price-fp166-v1.tsv" 2> "$work/components-v1.tsv" || { cat "$work/components-v1.tsv" >&2; exit 1; }
diff -u "$root/manifests/PDP6-PRICE-FP166-20261203-V1.tsv" "$work/price-fp166-v1.tsv"
head -n 97 "$work/components-v1.tsv" > "$work/model-v1.tsv"
diff -u "$root/manifests/PDP6-PRICE-FP166-MODEL-20261203-V1.tsv" "$work/model-v1.tsv"
test "$(tail -1 "$work/components-v1.tsv")" = 'FP166 55296 samples PASS; mathematical discrepancies 1236 (before outer addressing replication)'
printf 'PDP-6 FP166 price samples: PASS\n'
