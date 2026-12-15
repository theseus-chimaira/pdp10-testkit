# Shared private build for direct AAP C probes. Source from a test root.
# The caller supplies its actual fixture name and any extra source files.
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd)
: "${TMPDIR:=$HOME/tmp}"
mkdir -p "$TMPDIR"
aap=${PDP6_AAP_ROOT:-"$root/../pdp6"}

aap_direct_run()
{
    name=$1
    shift
    work=$(mktemp -d "$TMPDIR/aap-$name.XXXXXXXX")
    trap 'rm -rf "$work"' EXIT HUP INT TERM
    "${CC:-cc}" -std=c99 -D_DEFAULT_SOURCE -O2 \
        -ffunction-sections -fdata-sections -I"$aap/emu" \
        "$root/misc/compat/test-aap-$name.c" "$@" \
        -Wl,--gc-sections -lpthread -lm -o "$work/check"
    "$work/check"
}
