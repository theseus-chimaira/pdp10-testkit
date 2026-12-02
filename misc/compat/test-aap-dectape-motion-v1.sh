#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
export TMPDIR
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/aap-dectape-motion-v1.XXXXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}
cc -std=gnu99 -O2 -Wall -Wno-parentheses -I"$aap/emu" \
    "$root/misc/compat/test-aap-dectape-motion-v1.c" \
    "$aap/emu/dt.c" "$aap/emu/dc.c" -o "$work/check"
cc -std=gnu99 -O2 "$aap/tools/dtr2dta.c" -o "$work/dta2dtr"
python3 - "$work/source.dta" <<'PY'
import struct
import sys
with open(sys.argv[1], "wb") as out:
    for block in range(0o1102):
        for index in range(128):
            out.write(struct.pack("<II", block + 1, index))
PY
"$work/dta2dtr" <"$work/source.dta" >"$work/a.dtr"
cp "$work/a.dtr" "$work/b.dtr"
cp "$work/a.dtr" "$work/c.dtr"
cp "$work/a.dtr" "$work/reference.dtr"
"$work/check" "$work/a.dtr" "$work/b.dtr" "$work/c.dtr"
for unit in a b c; do
    cmp "$work/reference.dtr" "$work/$unit.dtr"
done
echo "PASS: all read-only tape images unchanged"
