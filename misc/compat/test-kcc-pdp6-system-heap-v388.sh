#!/bin/sh
# Check the shared GCC-built native allocator from the actual KCC view.
# Scope: PDP-6, two KCC optimization settings, both models, no CPU sweep.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd -P)
. "$root/tools/pdp10-env.sh"
pdp10_setup_env
export TMPDIR="${TMPDIR:-$HOME/tmp}"
case $# in
    0)
        mkdir -p "$TMPDIR"
        work=$(mktemp -d "$TMPDIR/kcc-pdp6-system-heap.XXXXXXXX")
        trap 'rm -rf "$work"' EXIT HUP INT TERM
        ;;
    1)
        work=$1
        mkdir "$work"
        ;;
    *)
        echo "usage: $0 [workdir]" >&2
        exit 2
        ;;
esac
libdir="$KCC_LIBDIR/freestanding"
gccdir="$PDP10_PREFIX/lib/gcc-lib/pdp10-dec-none/3.2/freestanding"
cmp "$libdir/libp10heap-arena.a" "$gccdir/libp10heap-arena.a"
cmp "$libdir/p10heap-arena.s" "$gccdir/p10heap-arena.s"
libgcc=$("$PDP10_GCC" -print-libgcc-file-name)
compiler_prefix=$(PYTHONPATH="$root/tools" python3 - "$work" "$PDP10_PREFIX" <<'PY'
import sys
from compiler_stdlib_prefix import prepare_script_prefix
print(prepare_script_prefix(sys.argv[1], sys.argv[2], 'kcc'))
PY
)
for mode in opt noopt; do
    set --
    if [ "$mode" = noopt ]; then set -- -n; fi
    asm="$work/client-$mode.s"
    "$KCC" -S -v=nostats -m=gas -x=pdp6 "$@" \
        -I"$KCC_LIBDIR/include" -o "$asm" \
        "$root/misc/compat/gcc-p10heap-arena-v1.c"
    for model in aap simh; do
        PDP10_PREFIX="$compiler_prefix" "$P10RUN" --machine pdp6 \
            --emulator "$model" --mode deposit --exec-mode step \
            --step-limit 3000000 --timeout 25 \
            --workdir "$work/run-$mode-$model" --name "kcc-heap-$mode-$model-v388" \
            --expect __test_exit=0 \
            "$root/support/crt0-upstream-v1.s" "$asm" \
            "$libdir/p10heap-arena.s" \
            "$root/support/exit-v1.s" "$root/support/abort-v1.s"
        echo "PASS: $mode $model"
    done
done
"$PDP10_PREFIX/bin/das" -F -C -O "$work/client.dobj" "$work/client-noopt.s"
for name in crt0-upstream exit abort; do
    "$PDP10_PREFIX/bin/das" -F -C -O "$work/$name.dobj" "$root/support/$name-v1.s"
done
"$PDP10_PREFIX/bin/dlink" -b 01000 -o "$work/archive.dxr" \
    -M "$work/archive.map" "$work/crt0-upstream.dobj" "$work/client.dobj" \
    "$work/exit.dobj" "$work/abort.dobj" \
    "$libdir/libp10heap-arena.a" "$libdir/libp10c.a" "$libgcc"
for name in malloc free calloc realloc p10heap_init; do
    grep -q "^$name[[:space:]]" "$work/archive.map"
done
if "$PDP10_PREFIX/bin/dlink" -b 01000 -o "$work/no-heap.dxr" \
    "$work/crt0-upstream.dobj" "$work/client.dobj" \
    "$work/exit.dobj" "$work/abort.dobj" "$libdir/libp10c.a" "$libgcc" \
    > "$work/no-heap.log" 2>&1; then
    echo 'unexpected successful link without heap provider' >&2
    exit 1
fi
grep -Ei 'undefined symbol: (malloc|free|calloc|realloc|p10heap_init)' "$work/no-heap.log"
echo 'PASS: KCC heap archive extraction and negative link'
