#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-price-round-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=c99 -D_DEFAULT_SOURCE -O2 -ffunction-sections -fdata-sections \
    -I"$aap/emu" "$root/misc/compat/test-aap-price-round-v1.c" \
    "$aap/emu/mem.c" "$aap/emu/threading.c" "$aap/tools/pdp6common.c" \
    -Wl,--gc-sections -lpthread -lm -o "$work/check-v1"
# With no argument, the registered manual diagnostic tests all
# floating families and fails on an unresolved arithmetic result.
if [ "${1:-}" = addsub ]; then
    "$work/check-v1" addsub > "$work/round-addsub-v1.tsv"
    diff -u "$root/manifests/PDP6-PRICE-ROUND-ADDSUB-20261203-V1.tsv" "$work/round-addsub-v1.tsv"
else
    "$work/check-v1" "$@"
fi
printf 'PDP-6 round v1: PASS\n'
