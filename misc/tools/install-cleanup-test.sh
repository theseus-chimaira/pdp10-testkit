#!/bin/sh
set -eu

: "${TMPDIR:?TMPDIR must be set}"
: "${PDP10_TOOLS_REPO:?PDP10_TOOLS_REPO must be set}"
BUILD_ROOT=${BUILD_ROOT:-$TMPDIR/pdp10-tools-install-build-$$}
root=$(CDPATH= cd -- "$PDP10_TOOLS_REPO" && pwd)
work=$TMPDIR/pdp10-tools-install-cleanup-$$
trap 'rm -rf "$work"' EXIT HUP INT TERM

prefix=$work/root/usr/local
bindir=$prefix/bin
mkdir -p "$bindir"
printf 'independent CSIX owner\n' > "$work/csix-owner"
cp "$work/csix-owner" "$bindir/csix"
chmod 755 "$bindir/csix"

stale='p10super pdp10-dec-none-ar pdp10-dec-none-ranlib dxr2rim mkrim mkrim.py p10bare p10bare.py'
for f in $stale
do
    printf 'stale\n' > "$bindir/$f"
done

${MAKE:-make} -C "$root" install BUILD_ROOT="$BUILD_ROOT" \
        PDP10_PREFIX=/usr/local DESTDIR="$work/root" >/dev/null

for f in $stale
do
    test ! -e "$bindir/$f" || {
        echo "install left stale tool: $f" >&2
        exit 1
    }
done

test -x "$bindir/p10run"
test -x "$bindir/darc"
cmp "$work/csix-owner" "$bindir/csix"
test -x "$bindir/csix"
test -L "$bindir/pdp10-dec-none-darc"

${MAKE:-make} -C "$root" uninstall BUILD_ROOT="$BUILD_ROOT" \
        PDP10_PREFIX=/usr/local DESTDIR="$work/root" >/dev/null

cmp "$work/csix-owner" "$bindir/csix"
for f in dlink darc p10run \
    pdp10-dec-none-darc $stale
do
    test ! -e "$bindir/$f" || {
        echo "uninstall left tool: $f" >&2
        exit 1
    }
done

echo "install stale-tool cleanup contract: PASS"
