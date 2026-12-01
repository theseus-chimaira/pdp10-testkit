#!/bin/sh
set -eu

: "${TMPDIR:?TMPDIR must be set}"
: "${KCC_SOURCE:?KCC_SOURCE must point to the KCC tree}"
: "${PDP10_PREFIX:?PDP10_PREFIX must be set}"

HOSTCC=${HOSTCC:-cc}
root=$(CDPATH= cd -- "$KCC_SOURCE" && pwd -P)
work="$TMPDIR/kcc-phase-byte-identity-20261006-$$"
trap 'rm -rf "$work"' EXIT HUP INT TERM
mkdir -p "$work/bin" "$work/int" "$work/split" "$work/kpt"
mkdir -p "$work/kir" "$work/kp2" "$work/kp2-kir" "$work/kopt" "$work/kopt-kir"

all_src='cc.c ccasmb.c cccreg.c cccse.c cccode.c ccdata.c ccdbug.c ccdecl.c ccerr.c cceval.c ccgen.c ccgen1.c ccgen2.c ccgswi.c ccjskp.c cclex.c ccnode.c ccout.c ccoututil.c ccpp.c ccsrc.c ccreg.c ccstmt.c ccsym.c cctype.c ccopt.c ccvla.c'
cpp_src='cc.c ccasmb.c ccdata.c ccerr.c ccout.c ccpp.c ccppout.c ccsym.c ccsrc.c'
core_src='cc.c ccasmb.c cccreg.c cccse.c cccode.c ccdata.c ccdbug.c ccdecl.c ccerr.c cceval.c ccgen.c ccgen1.c ccgen2.c ccgswi.c ccjskp.c cclex.c ccnode.c ccout.c ccoututil.c ccreg.c ccstmt.c ccsym.c cctype.c ccopt.c ccppin.c ccvla.c'
kparse_src='cc.c ccasmb.c ccdata.c ccdbug.c ccdecl.c ccerr.c cceval.c cclex.c ccnode.c ccppin.c ccstmt.c ccsym.c cctype.c ccoututil.c cckirwrite.c ccbind.c ccvla.c'
kgen_src='cc.c ccasmb.c cccreg.c cccse.c cccode.c ccdata.c ccdbug.c ccerr.c cceval.c ccgen.c ccgen1.c ccgen2.c ccgswi.c ccjskp.c ccnode.c ccreg.c ccsym.c cctype.c ccopt.c ccoututil.c cckpwrite.c cckpout.c cckirread.c ccvla.c'
kopt_src='cckopt.c cckpread.c ccout.c ccoututil.c ccdata.c ccerr.c ccasmb.c'

have_kgen=0
if [ -f "$root/cckpout.c" ] && [ -f "$root/cckopt.c" ]; then
    have_kgen=1
fi
have_kparse=0
if [ -f "$root/cckirwrite.c" ] && [ -f "$root/cckirread.c" ]; then
    have_kparse=1
fi
if [ "${KCC_REQUIRE_KGEN:-0}" = 1 ] && [ "$have_kgen" != 1 ]; then
    echo 'phase-byte-identity: required KGEN/KOPT sources are missing' >&2
    exit 1
fi
if [ "${KCC_REQUIRE_KPARSE:-0}" = 1 ] && [ "$have_kparse" != 1 ]; then
    echo 'phase-byte-identity: required KPARSE/KIR5 sources are missing' >&2
    exit 1
fi

build_host_phase()
{
    out=$1
    defs=$2
    shift 2
    (
        cd "$root"
        # shellcheck disable=SC2086
        "$HOSTCC" -std=c99 -funsigned-char -O2 \
            -DHOST_DAIMOS=1 -DHOST_UNIX=0 $defs "$@" \
            "$KCC_TESTKIT_ROOT/misc/kcc-regression/host-daimos-path-v1.c" \
            -o "$out"
    )
}

KCC_TESTKIT_ROOT=$(CDPATH= cd -- "$(dirname "$0")/../.." && pwd -P)

# shellcheck disable=SC2086
build_host_phase "$work/bin/kcc-integrated" '' $all_src
# shellcheck disable=SC2086
build_host_phase "$work/bin/kcpp" '-DKCC_PHASE_CPP=1' $cpp_src
# shellcheck disable=SC2086
build_host_phase "$work/bin/kcc1" '-DKCC_PHASE_CORE=1' $core_src
if [ "$have_kgen" = 1 ]; then
    # shellcheck disable=SC2086
    build_host_phase "$work/bin/kgen" '-DKCC_PHASE_GEN=1' $kgen_src
    # shellcheck disable=SC2086
    build_host_phase "$work/bin/kopt" '-DKCC_PHASE_OPT=1' $kopt_src
fi
if [ "$have_kparse" = 1 ]; then
    # shellcheck disable=SC2086
    build_host_phase "$work/bin/kparse" '-DKCC_PHASE_PARSE=1' $kparse_src
fi

run_mode()
{
    mode=$1
    wideprobe="$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-wide-literal-v36b.c"
    if [ "${KCC_PHASE_WIDE_ONLY:-0}" = 1 ]; then
        set -- "$wideprobe"
    else
        # shellcheck disable=SC2086
        set -- $all_src "$wideprobe" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-oldstyle-parameter-objects-v61w.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-vla-parameter-bounds-v61w.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-df-sf-rounding-v61w.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-extern-scope-v61y.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-pair-push-v61z.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-large-layout-v61z.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-df-full-arithmetic-v62a.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-df-operand-words-v62b.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-target-fp-constants-v62c.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-byte-cast-load-v62g.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-byte-cast-packed-v62g.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-runtime-helper-linkage-v62j.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-bool-field-storage-v66h.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-c99-headers-v66i.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-c99-digraphs-v66j.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-c99-pragma-v66k.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-c99-array-param-v66l.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-identifiers-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-identifiers-namespaces-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-address-array-function-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-address-static-byte-array-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/base/base_vla.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-trigraphs-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-trigraph-order-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-constraint-valid-types-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-ucn-narrow-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-ucn-literal-spelling-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-ucn-execution-v66s.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-ucn-identifier-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-ucn-identifier-identity-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/regression/kcc-ucn-function-name-v66t.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-arguments-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-nesting-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-macro-operations-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-call-vectors-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-conditional-branches-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-switch-cases-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-wide-string-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-limit-include-depth-v1.c" \
            "$KCC_TESTKIT_ROOT/tests/semantic/c99/c99-restrict-compatibility-v1.c" \
            "$KCC_TESTKIT_ROOT/misc/kcc-regression/kcc-word36-v65h.c"
    fi
    total=$#
    case "$mode" in
    opt) optflag=-O ;;
    noopt) optflag=-n ;;
    *) echo "bad mode: $mode" >&2; exit 2 ;;
    esac

    n=0
    for src do
        b=${src##*/}
        b=${b%.c}
        # Native phase paths have a 102-character limit.
        if [ "$src" = "$wideprobe" ]; then b=wide36; fi
        stdflag=-Pgnu99
        case "$b" in
            kcc-oldstyle-parameter-objects-v61w) b=param61w ;;
            kcc-vla-parameter-bounds-v61w) b=vla61w ;;
            kcc-df-sf-rounding-v61w) b=round61w ;;
            kcc-extern-scope-v61y) b=scope61y ;;
            kcc-pair-push-v61z) b=pair61z ;;
            kcc-large-layout-v61z) b=layout61z ;;
            kcc-df-full-arithmetic-v62a) b=df62a ;;
            kcc-df-operand-words-v62b) b=df62b ;;
            kcc-target-fp-constants-v62c) b=fp62c ;;
            kcc-byte-cast-load-v62g) b=byte62g ;;
            kcc-byte-cast-packed-v62g) b=packed62g ;;
            kcc-runtime-helper-linkage-v62j) b=helper62j ;;
            kcc-bool-field-storage-v66h) b=bool66h ;;
            kcc-c99-headers-v66i) b=c99hdr66i; stdflag=-Pc99 ;;
            kcc-c99-digraphs-v66j) b=digraph66j; stdflag=-Pc99 ;;
            kcc-c99-pragma-v66k) b=pragma66k; stdflag=-Pc99 ;;
            kcc-c99-array-param-v66l) b=arr66l; stdflag=-Pc99 ;;
            c99-limit-identifiers-v1) b=idlim66n; stdflag=-Pc99 ;;
            c99-trigraphs-v1) b=tri66p; stdflag=-Pc99 ;;
            c99-trigraph-order-v1) b=triord66p; stdflag=-Pc99 ;;
            c99-constraint-valid-types-v1) b=constr66q; stdflag=-Pc99 ;;
            c99-ucn-narrow-v1) b=ucnn66s; stdflag=-Pc99 ;;
            c99-ucn-literal-spelling-v1) b=ucnsp66s; stdflag=-Pc99 ;;
            kcc-ucn-execution-v66s) b=ucnex66s; stdflag=-Pc99 ;;
            c99-ucn-identifier-v1) b=ucnid66t; stdflag=-Pc99 ;;
            c99-ucn-identifier-identity-v1) b=ucneq66t; stdflag=-Pc99 ;;
            kcc-ucn-function-name-v66t) b=ucnfn66t; stdflag=-Pc99 ;;
            c99-limit-switch-cases-v1) b=sw66u; stdflag=-Pc99 ;;
            c99-limit-wide-string-v1) b=wide66u; stdflag=-Pc99 ;;
            c99-limit-include-depth-v1) b=inc66u; stdflag=-Pc99 ;;
            c99-restrict-compatibility-v1) b=res66u; stdflag=-Pc99 ;;
            c99-limit-arguments-v1) b=lim066r; stdflag=-Pc99 ;;
            c99-limit-nesting-v1) b=lim166r; stdflag=-Pc99 ;;
            c99-limit-macro-operations-v1) b=lim266r; stdflag=-Pc99 ;;
            c99-limit-call-vectors-v1) b=lim366r; stdflag=-Pc99 ;;
            c99-limit-conditional-branches-v1) b=lim466r; stdflag=-Pc99 ;;
            c99-address-array-function-v1) b=addr66o; stdflag=-Pc99 ;;
            c99-address-static-byte-array-v1) b=bytearr66o; stdflag=-Pc99 ;;
            base_vla) b=vlabase66o; stdflag=-Pc99 ;;
            c99-identifiers-namespaces-v1) b=idnames66n; stdflag=-Pc99 ;;
        esac
        n=$((n + 1))
        printf 'phase-byte-identity %s [%02d/%02d] %s\n' "$mode" "$n" "$total" "$src"

        # External fixtures are standalone sources. Stage their exact bytes
        # under short names in the private work directory so a deep testkit
        # checkout cannot exceed the native compiler's filename limit.
        input=$src
        case "$src" in
            /*) input="$work/$b.c"; cp "$src" "$input" ;;
        esac
        if [ "$b" = inc66u ]; then
            cp -R "$KCC_TESTKIT_ROOT/support/include/c99-limit-includes-v1" "$work/"
        fi
        common="$stdflag $optflag -x=pdp6 -m=gas -DHOST_DAIMOS=1 -DHOST_UNIX=0 -Iself/include/ -Hself/include/ -I$work/"
        (
            cd "$root"
            # shellcheck disable=SC2086
            "$work/bin/kcc-integrated" $common -S "$input" \
                -o "$work/int/$b-$mode.s" >/dev/null
            # shellcheck disable=SC2086
            "$work/bin/kcpp" $common "$input" > "$work/kpt/$b-$mode.kpt"
        )
        "$work/bin/kcc1" "$stdflag" "$optflag" -x=pdp6 -m=gas -S \
            "$work/kpt/$b-$mode.kpt" -o "$work/split/$b-$mode.s" >/dev/null

        if ! cmp -s "$work/int/$b-$mode.s" "$work/split/$b-$mode.s"; then
            echo "phase-byte-identity: mismatch for $src ($mode): integrated vs KCPP/KCC1" >&2
            diff -u "$work/int/$b-$mode.s" "$work/split/$b-$mode.s" | sed -n '1,160p' >&2 || true
            exit 1
        fi

        if [ "$have_kgen" = 1 ] && [ "$have_kparse" != 1 ]; then
            "$work/bin/kgen" "$stdflag" "$optflag" -x=pdp6 -m=gas -S \
                "$work/kpt/$b-$mode.kpt" -o "$work/kp2/$b-$mode.kp2" >/dev/null
            "$work/bin/kopt" "$work/kp2/$b-$mode.kp2" \
                -o "$work/kopt/$b-$mode.s"
            if ! cmp -s "$work/int/$b-$mode.s" "$work/kopt/$b-$mode.s"; then
                echo "phase-byte-identity: mismatch for $src ($mode): integrated vs KCPP/KGEN/KOPT" >&2
                diff -u "$work/int/$b-$mode.s" "$work/kopt/$b-$mode.s" | sed -n '1,160p' >&2 || true
                exit 1
            fi
        fi
        if [ "$have_kparse" = 1 ] && [ "$have_kgen" = 1 ]; then
            "$work/bin/kparse" "$stdflag" "$optflag" -x=pdp6 -m=gas -S \
                "$work/kpt/$b-$mode.kpt" -o "$work/kir/$b-$mode.kir" >/dev/null
            "$work/bin/kgen" "$stdflag" "$optflag" -x=pdp6 -m=gas -S \
                "$work/kir/$b-$mode.kir" -o "$work/kp2-kir/$b-$mode.kp2" >/dev/null
            "$work/bin/kopt" "$work/kp2-kir/$b-$mode.kp2" \
                -o "$work/kopt-kir/$b-$mode.s"
            if [ "$mode" = noopt ] &&
                ! cmp -s "$work/int/$b-$mode.s" "$work/kopt-kir/$b-$mode.s"; then
                echo "phase-byte-identity: mismatch for $src ($mode): integrated vs KCPP/KPARSE/KGEN/KOPT" >&2
                diff -u "$work/int/$b-$mode.s" "$work/kopt-kir/$b-$mode.s" | sed -n '1,160p' >&2 || true
                exit 1
            fi
            # KPARSE's bindopt deliberately normalizes optimized trees.
            # The integrated KCC and KCC1 paths do not run bindopt and
            # therefore cannot be byte-identical at -O.  At -n bindopt
            # is disabled, so enforce complete phase identity there.
            test -s "$work/kopt-kir/$b-$mode.s"
            if [ "$b" = kcc-word36-v65h ]; then
                grep -F '%WORD36(' "$work/int/$b-$mode.s" > "$work/word36-int"
                grep -F '%WORD36(' "$work/kopt-kir/$b-$mode.s" > "$work/word36-split"
                test "$(wc -l < "$work/word36-int")" -eq 6
                cmp "$work/word36-int" "$work/word36-split"
                echo "KPCODED WORD36 initializer transport: PASS ($mode)"
            fi
            if [ "$src" = "$wideprobe" ]; then
                # The 36-bit escape has nonzero bits above the host's
                # usual 32-bit int. Also retain the Unicode wide value.
                grep -Eq '\.word[[:space:]]+0?44321263611([[:space:]]|$)' "$work/kopt-kir/$b-$mode.s"
                grep -Eq '\.word[[:space:]]+0?373000([[:space:]]|$)' "$work/kopt-kir/$b-$mode.s"
                echo "KIR5 wide string word transport: PASS ($mode)"
            fi
        fi
    done

    if [ "$have_kparse" = 1 ] && [ "$have_kgen" = 1 ]; then
        # Verify the complete KPTB/KIR5/KPCODED pipeline transports exact
        # PDP-10 float words, including those lost by IEEE binary32.
        probe="$work/floatfold.c"
        cp "$KCC_TESTKIT_ROOT/tests/semantic/kcc-pdp6-float-fold-v1.c" "$probe"
        (
            cd "$root"
            # shellcheck disable=SC2086
            "$work/bin/kcpp" $common "$probe" > "$work/kpt/floatfold-$mode.kpt"
        )
        "$work/bin/kparse" -Pgnu99 "$optflag" -x=pdp6 -m=gas -S \
            "$work/kpt/floatfold-$mode.kpt" -o "$work/kir/floatfold-$mode.kir"
        "$work/bin/kgen" -Pgnu99 "$optflag" -x=pdp6 -m=gas -S \
            "$work/kir/floatfold-$mode.kir" \
            -o "$work/kp2-kir/floatfold-$mode.kp2"
        "$work/bin/kopt" "$work/kp2-kir/floatfold-$mode.kp2" \
            -o "$work/kopt-kir/floatfold-$mode.s"
        if ! grep -q '0234400000002' "$work/kopt-kir/floatfold-$mode.s"; then
            echo "phase-byte-identity: target float lost precision in KPCODED ($mode)" >&2
            exit 1
        fi
        echo "KPCODED exact 27-bit float phase transport: PASS ($mode)"
    fi
}

run_mode opt
run_mode noopt
# Inline emission order can legitimately differ between the assembly spool
# and KIR prepass. Prove actual multi-unit linkage instead of byte identity.
if [ "$have_kparse" = 1 ] && [ "$have_kgen" = 1 ]; then
    python3 "$KCC_TESTKIT_ROOT/tools/test-kcc-inline-linkage-v66m.py" --phase-bin "$work/bin"
    python3 "$KCC_TESTKIT_ROOT/tools/test-c99-identifier-linkage-v1.py" --phase-bin "$work/bin" --out-dir "$work/identifiers"
    python3 "$KCC_TESTKIT_ROOT/tools/test-kcc-constraints-v66q.py" --phase-bin "$work/bin"
    python3 "$KCC_TESTKIT_ROOT/tools/test-kcc-translation-limits-v66r.py" --phase-bin "$work/bin"
    python3 "$KCC_TESTKIT_ROOT/tools/test-c99-ucn-linkage-v1.py" --compiler kcc --phase-bin "$work/bin" --out-dir "$work/ucn-linkage"
    # The independent identifier suite emits its complete result table.
fi
echo 'kcc-phase-byte-identity: PASS'
