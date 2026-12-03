#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-transfer-v2.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-transfer-v2.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v2"
"$work/check-v2" > "$work/price-transfer-v2.tsv"
diff -u "$root/manifests/PDP6-PRICE-TRANSFER-20261203-V2.tsv" "$work/price-transfer-v2.tsv"
python3 "$root/tools/derive-pdp6-transfer-price-v1.py" \
    --extended "$work/price-transfer-v2.tsv"
printf 'PDP-6 static transfer v2: PASS\n'
