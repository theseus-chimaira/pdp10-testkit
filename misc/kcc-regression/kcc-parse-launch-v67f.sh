#!/bin/sh
# Exercise the relocated KCPP option parser and KPARSE worker. The shim
# substitutes POSIX exec/unlink only at the DAIMOS system call boundary.
set -eu
: "${TMPDIR:?}"
: "${KCC_SOURCE:?}"
root=$(CDPATH= cd -- "$KCC_SOURCE" && pwd -P)
here=$(CDPATH= cd -- "$(dirname "$0")" && pwd -P)
work="$TMPDIR/kcc-parse-launch-v67f-$$"
mkdir "$work"
trap 'rm -rf "$work"' EXIT HUP INT TERM
HOSTCC=${HOSTCC:-cc}
cpp_src=$(sed -n "s/^cpp_src='\(.*\)'/\1/p" "$here/kcc-phase-byte-identity-20261006.sh")
parse_src=$(sed -n "s/^kparse_src='\(.*\)'/\1/p" "$here/kcc-phase-byte-identity-20261006.sh")
(
    cd "$root"
    "$HOSTCC" -std=c99 -funsigned-char -O2 -DHOST_DAIMOS=1 -DHOST_UNIX=0 -DTEST_CPP -DKCC_PHASE_CPP=1 -DKCC_NATIVE_MERGED_V64J=1 $cpp_src "$here/host-parse-launch-v67f.c" -o "$work/frontend"
) &
a=$!
(
    cd "$root"
    "$HOSTCC" -std=c99 -funsigned-char -O2 -DHOST_DAIMOS=1 -DHOST_UNIX=0 -DKCC_PHASE_PARSE=1 -DKCC_PARSE_WORKER_V67F=1 $parse_src "$here/host-parse-launch-v67f.c" -o "$work/worker"
) &
b=$!
(
    cd "$root"
    "$HOSTCC" -std=c99 -funsigned-char -O2 -DHOST_DAIMOS=1 -DHOST_UNIX=0 -DKCC_PHASE_PARSE=1 $parse_src "$here/host-parse-launch-v67f.c" -o "$work/reference"
) &
c=$!
wait "$a"; wait "$b"; wait "$c"
cd "$work"
export KCC_TEST_MANIFEST="$work/launch.cfg" KCC_TEST_WORKER="$work/worker"
export KCC_TEST_FRONTEND="$work/frontend" KCC_TEST_CHAIN="$work/chain.log"
cat > probe.c <<'SRC'
static int f(int x) { return x ? x+1 : x-1; }
int main(void) { int x[20]; x[0]=f(5); return x[0]!=6; }
SRC
for mode in -n -O; do
    for cpu in pdp6 ka10 ki10 ks10; do
        ./frontend -Pgnu99 -x=$cpu -m=gas "$mode" -o probe.kpt probe.c
        ./reference -Pgnu99 -T=$cpu -m=gas "$mode" -o ref.kir probe.kpt
        ./worker -Pgnu99 -T=$cpu -m=gas "$mode" -o got.kir probe.kpt
        cmp ref.kir got.kir
        test ! -f launch.cfg
        echo "PASS: $cpu $mode KIR identity"
    done
done
cp probe.kpt second.kpt
./reference -Pgnu99 -T=pdp6 -m=gas -n probe.kpt second.kpt
mv probe.kir ref1.kir
mv second.kir ref2.kir
./worker -Pgnu99 -T=pdp6 -m=gas -n probe.kpt second.kpt
cmp probe.kir ref1.kir
cmp second.kir ref2.kir
echo 'PASS: multi-file relay'
printf '%s\n' '-Pgnu99 -T=pdp6 -m=gas -n -o indirect.kir probe.kpt' > args.txt
./worker @args.txt
cmp indirect.kir ref1.kir
echo 'PASS: indirect argument relay'
printf 'BAD!' > launch.cfg
if ./worker -J="$work/launch.cfg"; then exit 1; fi
test ! -f launch.cfg
echo 'PASS: malformed manifest'
export KCC_TEST_CHAIN_NORMAL=1 KCC_TEST_KPT="$work/normal.kpt"
export KCC_TEST_KIR="$work/normal.kir" KCC_TEST_KP="$work/normal.kp" KCC_TEST_OUT="$work/normal.s"
./frontend -Pgnu99 -x=pdp6 -m=gas -R="$KCC_TEST_KPT" probe.c
printf '%s\n' "$KCC_TEST_KIR" "$KCC_TEST_KP" "$KCC_TEST_OUT" 0 > expected.log
cmp chain.log expected.log
test ! -f launch.cfg
test ! -f normal.kpt
test ! -f normal.kir
echo 'PASS: normal compiler chain and cleanup'
