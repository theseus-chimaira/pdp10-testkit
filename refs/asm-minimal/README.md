# Minimum-RAM assembly calibration

A manual calibration using existing DAS, p10run, p10perf and Policy,
not a new verifier. Range task: signed 36-bit AC1 in [-16,0), return
canonical 0/1. Volatile AC0..7, preserved AC10..17, dead arithmetic
flags, standard PUSHJ/POPJ. See pdp10-asm/references/idioms.md.

Canonical registered entry point (from pdp10-testkit, with a matched
compiler-runtime prefix):

    ./run-misc-tests.sh run-id asm-minimal --manual

The registered runner uses the same sources and existing harness,
compares public DAS objects to runner objects, and retains p10perf
comparison reports including the expected slower increment variant.
2026-12-14 registered replay: all nine native executions PASS;
branch/skip timing comparison passes, skip/increment fails as expected.

For manual reproduction, generate the expanded existing driver (75 cases) and run each of
range-branch.s, range-skip.s and range-increment.s as the second module:

```sh
export TMPDIR="${TMPDIR:-$HOME/tmp}" P10PERF_AAP_V2=1
mkdir -p "$TMPDIR"
work=$(mktemp -d "$TMPDIR/asm-minimal.XXXXXX")
python3 range-driver.py > "$work/driver.s"
for variant in branch skip increment; do
    das -K -C -T "$work" -O "$work/$variant.dobj" "range-$variant.s"
    for target in pdp6:simh pdp6:aap ka10:simh; do
        cpu=${target%:*}
        emu=${target#*:}
        p10run --machine "$cpu" --emulator "$emu" \
            --mode deposit --exec-mode step --step-limit 150000 \
            --timeout 90 --workdir "$work/$variant-$cpu-$emu" \
            --name guest --expect fail_id=0 \
            "$work/driver.s" "range-$variant.s"
    done
done
p10perf compare --same-workload "$work/skip-pdp6-aap/guest.report.txt" \
    "$work/increment-pdp6-aap/guest.report.txt"
```

Inspect exit status, actual HALT, result=PASS, fail_id and public
DAS/runner object equality. Keep failed timing gates; the increment
variant is slower than skip. Match model identity and workload.
2026-12-14: nine successful executions, 675 result checks, final SP
and AC10..16 checked per case. Whole linked image 1753/1751/1751,
BSS 8 unchanged, each routine uses one live return word, no frame.
PDP-6 AAP full-driver logical ticks 10967610/10770761/11087040.
Evidence HOME/tmp/pdp10-asm-minimal.Ww4oHx.
These are best tested alternatives, not an absolute minimality
proof or physical speed measurement. The driver generation matches
the exact measured source byte-for-byte. The formerly held-apart
negative interval task is now public skill material; do not use it
as an unseen task for any future independent skill evaluation.
