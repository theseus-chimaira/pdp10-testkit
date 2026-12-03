#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-fpadd-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
src="$root/misc/compat/test-aap-price-fpadd-v1.c"
manifest="$root/manifests/PDP6-FPADD-PRICE-20261203-V1.tsv"
cc -std=c99 -O2 -DFPADD_PREDICT_ONLY "$src" -o "$work/predict-v1"
"$work/predict-v1" > "$work/predicted-v1.tsv"
diff -u "$manifest" "$work/predicted-v1.tsv"
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$src" "$aap/emu/mem.c" "$aap/emu/threading.c" \
    "$aap/tools/pdp6common.c" -Wl,--gc-sections -lpthread -lm -o "$work/check-v1"
"$work/check-v1" > "$work/measured-v1.tsv"
diff -u "$work/predicted-v1.tsv" "$work/measured-v1.tsv"
printf 'PDP-6 static floating ADD/SUB: PASS\n'
