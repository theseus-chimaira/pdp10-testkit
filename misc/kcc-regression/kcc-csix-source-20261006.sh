#!/bin/sh
set -eu

: "${TMPDIR:?TMPDIR must be set}"
: "${KCC_SOURCE:?KCC_SOURCE must point to the KCC tree}"

HOSTCC=${HOSTCC:-cc}
root=$(CDPATH= cd -- "$KCC_SOURCE" && pwd -P)
testkit=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd -P)
: "${PDP10_PREFIX:?PDP10_PREFIX must be set}"
CSIX=${CSIX:-$PDP10_PREFIX/bin/csix}
work="$TMPDIR/kcc-csix-source-20261006-$$"
trap 'rm -rf "$work"' EXIT HUP INT TERM
mkdir -p "$work/bin" "$work/ascii" "$work/packed" "$work/csix"

if [ ! -f "$root/ccsrc.c" ] || [ ! -f "$root/ccsrc.h" ]; then
    echo 'kcc-csix-source: source reader implementation missing' >&2
    exit 1
fi

cat > "$work/ascii/Case.H" <<'EOF'
??=define UpperValue 15 ??/
+ 2
#define braces(x) ((x) ? '{' : '}')
EOF

cat > "$work/ascii/Main.C" <<'EOF'
??=include "Case.H"
int lower_name = UpperValue;
char *MixedString = "Aa@{|}~`\\n\\x41";
int tri_array[2] = ??< 1, 2 ??>;
int digraph(void) <% return tri_array<:0:>; %>
int main(void) { return braces(lower_name) == '{' && lower_name==17 ? 0 : 1; }
EOF

cp "$testkit/tests/semantic/c99/c99-trigraph-order-v1.c" "$work/ascii/Tri.C"
cp "$testkit/tests/semantic/regression/kcc-ucn-execution-v66s.c" "$work/ascii/Ucn.C"
cp "$testkit/tests/semantic/c99/c99-ucn-identifier-identity-v1.c" "$work/ascii/UcnId.C"
# An include directive at physical EOF must not be replayed as a character.
printf '??=include "Tail.H"\n' > "$work/ascii/End.C"
printf 'int main(void) ??< return 0; ??>\n' > "$work/ascii/Tail.H"

# Generate native 36-bit host containers for both plain packed ASCII and
# S6REC/C-SIX.  A host container is one 36-bit word in eight little-endian
# bytes; the high 28 container bits must be zero.
python3 - "$work/ascii" "$work/packed" "$work/csix" <<'PY'
import pathlib, struct, sys

srcdir = pathlib.Path(sys.argv[1])
packdir = pathlib.Path(sys.argv[2])
sixdir = pathlib.Path(sys.argv[3])

def hostword(w):
    return struct.pack('<Q', w & ((1 << 36) - 1))

def packed_ascii(data):
    out = bytearray()
    # Native text uses LF; normalize host CRLF before packing.
    data = data.replace(b'\r\n', b'\n')
    for off in range(0, len(data), 5):
        chunk = data[off:off+5]
        # Bit 0 is the 36th/spare bit in five-by-seven packed ASCII.  Set it
        # deliberately so the test proves KCPP ignores it.
        w = 1
        for i, ch in enumerate(chunk):
            if ch > 0x7f:
                raise SystemExit('non-ASCII fixture')
            w |= ch << (29 - 7*i)
        out += hostword(w)
    return bytes(out)

def csix_line(line):
    out = []
    for ch in line:
        c = ch
        if 'a' <= c <= 'z':
            out.append(c.upper())
        elif 'A' <= c <= 'Z':
            out.extend(('@', c))
        elif c == '@':
            out.extend(('@', '@'))
        elif c == '`':
            out.extend(('@', "'"))
        elif c == '{':
            out.extend(('@', '<'))
        elif c == '|':
            out.extend(('@', '!'))
        elif c == '}':
            out.extend(('@', '>'))
        elif c == '~':
            out.extend(('@', '-'))
        elif c == '\t':
            # Canonical host conversion expands to the next 8-column stop.
            col = len(out)
            out.extend(' ' * (8 - (col & 7)))
        elif 0x20 <= ord(ch) <= 0x5f:
            out.append(c)
        else:
            raise SystemExit('unencodable C-SIX fixture character %r' % c)
    return ''.join(out)

def csix_s6rec(data):
    text = data.decode('ascii').replace('\r\n', '\n')
    out = bytearray()
    # splitlines() would lose the final empty record distinction; emit one
    # S6REC record for each physical source line without the LF itself.
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines = lines[:-1]
    for line in lines:
        enc = csix_line(line)
        out += hostword((1 << 30) | len(enc))
        for off in range(0, len(enc), 6):
            chunk = enc[off:off+6]
            w = 0
            for i in range(6):
                v = 0
                if i < len(chunk):
                    o = ord(chunk[i])
                    if not 0x20 <= o <= 0x5f:
                        raise SystemExit('C-SIX physical char outside SIXBIT')
                    v = o - 0x20
                w = (w << 6) | v
            out += hostword(w)
    return bytes(out)

for name in ('Main.C', 'Case.H', 'Tri.C', 'End.C', 'Tail.H', 'Ucn.C', 'UcnId.C'):
    data = (srcdir / name).read_bytes()
    (packdir / name).write_bytes(packed_ascii(data))
    (sixdir / name).write_bytes(csix_s6rec(data))
PY

cpp_src='cc.c ccasmb.c ccdata.c ccerr.c ccout.c ccpp.c ccppout.c ccsym.c ccsrc.c'
(
    cd "$root"
    # shellcheck disable=SC2086
    "$HOSTCC" -std=c99 -funsigned-char -O2 -DHOST_DAIMOS=1 -DHOST_UNIX=0 \
        -DKCC_PHASE_CPP=1 $cpp_src -o "$work/bin/kcpp"
)

# Verify the real converter against the independent word encoder, including
# trigraphs straddling a SIXBIT word boundary and the generated line break.
for name in Main.C Case.H Tri.C End.C Tail.H Ucn.C UcnId.C; do
    "$CSIX" -e "$work/ascii/$name" "$work/actual.s6rec"
    cmp "$work/csix/$name" "$work/actual.s6rec"
    "$CSIX" -e -p "$work/packed/$name" "$work/actual-packed.s6rec"
    cmp "$work/csix/$name" "$work/actual-packed.s6rec"
    "$CSIX" -d "$work/actual.s6rec" "$work/decoded.c"
    cmp "$work/ascii/$name" "$work/decoded.c"
done

run_one()
{
    dir=$1
    source=$2
    dialect=$3
    out=$4
    (
        cd "$dir"
        "$work/bin/kcpp" "$dialect" -O -x=pdp6 -m=gas -I. -I"$PDP10_PREFIX/lib/kcc/include" "$source" > "$out"
    )
}

# All inputs have the same basenames and physical line numbers. Token
# streams include spelling, file and line provenance, not just output text.
for pair in 'Main.C -Pgnu99' 'Tri.C -Pc99' 'Tri.C -Pgnu99' 'End.C -Pc89' 'End.C -Pc99' 'Ucn.C -Pc99' 'UcnId.C -Pc99'; do
    set -- $pair
    for format in ascii packed csix; do
        run_one "$work/$format" "$1" "$2" "$work/$format.kpt"
    done
    cmp "$work/ascii.kpt" "$work/packed.kpt"
    cmp "$work/ascii.kpt" "$work/csix.kpt"
    # Also compare the integrated compiler output for all three encodings.
    for format in ascii packed csix; do
        (cd "$work/$format"; "$PDP10_PREFIX/bin/kcc" "$2" -n -x=pdp6 -m=gas -I. -I"$PDP10_PREFIX/lib/kcc/include" -S "$1" -o "$work/$format.s")
    done
    cmp "$work/ascii.s" "$work/packed.s"
    cmp "$work/ascii.s" "$work/csix.s"
done

# Annex D decimal digits may follow an identifier character, but must
# not begin one. Their range flags occupy numeric bit 32, including on
# ILP32 hosts. Check the first and last scalar of every digit range.
for digit in 0660 0669 06f0 06f9 0966 096f 09e6 09ef 0a66 0a6f 0ae6 0aef \
    0b66 0b6f 0be7 0bef 0c66 0c6f 0ce6 0cef 0d66 0d6f 0e50 0e59 \
    0ed0 0ed9 0f20 0f33; do
    printf 'int \\u%sx;\n' "$digit" > "$work/ascii/Digit.C"
    if (cd "$work/ascii" && "$PDP10_PREFIX/bin/kcc" -Pc99 -n -x=pdp6 -m=gas \
        -S Digit.C -o "$work/digit.s" >"$work/digit.log" 2>&1); then
        echo "kcc-csix-source: invalid initial digit U+$digit accepted" >&2
        exit 1
    fi
    grep -F 'Invalid universal character name in identifier' "$work/digit.log" >/dev/null
    printf 'int x\\u%s;\n' "$digit" >> "$work/ascii/DigitOk.C"
done
(cd "$work/ascii" && "$PDP10_PREFIX/bin/kcc" -Pc99 -n -x=pdp6 -m=gas \
    -S DigitOk.C -o "$work/digit-ok.s")

# Switch encodings across include boundaries in both directions. The saved
# parent decoder and translation lookahead must be restored independently.
run_one "$work/ascii" Main.C -Pgnu99 "$work/reference.kpt"
cp "$work/csix/Case.H" "$work/ascii/Case.H"
run_one "$work/ascii" Main.C -Pgnu99 "$work/mixed.kpt"
cmp "$work/reference.kpt" "$work/mixed.kpt"
cp "$work/packed/Case.H" "$work/csix/Case.H"
run_one "$work/csix" Main.C -Pgnu99 "$work/mixed.kpt"
cmp "$work/reference.kpt" "$work/mixed.kpt"

# A dangling C-SIX escape is a storage error, not an implicit literal '@'.
python3 - "$work/csix/Bad.C" <<'PY'
import pathlib, struct, sys
p = pathlib.Path(sys.argv[1])
def w(v): return struct.pack('<Q', v & ((1 << 36) - 1))
line = '@'
word = 0
for i, c in enumerate(line):
    word |= (ord(c) - 0x20) << (30 - 6*i)
p.write_bytes(w((1 << 30) | len(line)) + w(word))
PY
if (cd "$work/csix" && "$work/bin/kcpp" -Pgnu99 -O -x=pdp6 -m=gas Bad.C \
        >"$work/bad.kpt" 2>"$work/bad.err"); then
    echo 'kcc-csix-source: malformed trailing @ was accepted' >&2
    exit 1
fi

echo 'kcc-csix-source: PASS'
