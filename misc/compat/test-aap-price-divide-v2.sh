#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-divide-v2.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-divide-v2.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v1"
"$work/check-v1" "$root/manifests/PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv" > "$work/all-v2.tsv"
{ head -1 "$root/manifests/PDP6-PRICE-MULDIV-20261203-V1.tsv"; grep '^divide-' "$root/manifests/PDP6-PRICE-MULDIV-20261203-V1.tsv"; } > "$work/previous-v1.tsv"
head -n 5233 "$work/all-v2.tsv" > "$work/previous-v2.tsv"
diff -u "$work/previous-v1.tsv" "$work/previous-v2.tsv"
{ head -1 "$work/all-v2.tsv"; tail -n 5376 "$work/all-v2.tsv"; } > "$work/new-v2.tsv"
diff -u "$root/manifests/PDP6-PRICE-DIVIDE-WIDE-20261203-V2.tsv" "$work/new-v2.tsv"
printf 'PDP-6 divide v2: PASS\n'
