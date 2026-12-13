#!/usr/bin/env python3
"""Independent object encoding and fixed-base WORD36 link tests."""
import os
from pathlib import Path
import subprocess
import tempfile

HALF = (1 << 18) - 1
MASK = (1 << 36) - 1
TOOLS = Path(os.environ.get("DOBJ3_TOOLS") or
             Path(os.environ["PDP10_PREFIX"]) / "bin")
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")


def sixbit(s):
    v = 0
    for ch in s:
        v = (v << 6) | (ord(ch) - 32)
    return v


def halves(lh, rh):
    return (lh << 18) | rh


def name_words(name):
    result = []
    for pos in range(0, len(name), 4):
        word = 0
        for c in name[pos:pos + 4].ljust(4, "\0"):
            word = (word << 9) | ord(c)
        result.append(word)
    return result


def symbol(kind, sec, name, value):
    return [halves((kind << 15) | (sec << 12) | len(name), 0),
            value, *name_words(name)]


def record(sec, offset, kind, target, index, add):
    return [halves((sec << 15) | (kind << 12) | (target << 9), offset),
            index, add & MASK]


def object_words(version, text, data, bss, symbols, relocs, entry=0):
    return [sixbit("DOBJ%d " % version), halves(len(text), len(data)),
            halves(bss, len(symbols)), halves(len(relocs), 0), entry,
            *text, *data, *(w for s in symbols for w in s),
            *(w for r in relocs for w in r)]


def write(path, words):
    path.write_bytes(b"".join(w.to_bytes(8, "little") for w in words))


def read(path):
    raw = path.read_bytes()
    assert len(raw) % 8 == 0
    return [int.from_bytes(raw[i:i + 8], "little")
            for i in range(0, len(raw), 8)]


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dobj3-word36-v65f.", dir=TMP) as d:
        work = Path(d)
        checks = 0

        def run(tool, args, success=True):
            nonlocal checks
            p = subprocess.run([str(TOOLS / tool), *map(str, args)],
                               cwd=work, capture_output=True, text=True,
                               timeout=30)
            assert (p.returncode == 0) == success, (tool, args, p.stdout, p.stderr)
            checks += 1
            return p

        syms = [symbol(1, 1, "start", 0), symbol(1, 2, "fixture", 0),
                symbol(2, 0, "ext", 0)]
        # Text and data sites, all three local section identities, nonzero
        # section anchors, carry, borrow, full wrap, and a legacy RH18.
        rels = [record(1, 1, 7, 0, 3, 0o777777),
                record(2, 0, 7, 0, 3, -0o100000),
                record(2, 1, 7, 0, 3, MASK),
                record(2, 2, 7, 1, 1, 0o123456777777),
                record(2, 3, 7, 2, 2, -0o1000001),
                record(2, 4, 7, 3, 1, -0x10000000 - 1),
                record(2, 5, 7, 2, 7, 0),
                record(2, 6, 1, 2, 0, 1)]
        source = object_words(3, [0o254200000000, 0], [0] * 7, 2,
                              syms, rels, 1)
        root = work / "root.dobj"
        write(root, source)
        provider = work / "provider.dobj"
        write(provider, object_words(1, [0], [0o7654321], 1,
                                    [symbol(1, 2, "ext", 0)], []))
        archive = work / "provider.darc"
        run("darc", ["-o", archive, provider])
        # Archive writer must preserve DOBJ3 itself, not downgrade the magic.
        own_arc = work / "root.darc"
        run("darc", ["-o", own_arc, root])
        member = read(own_arc)
        at = member.index(sixbit("DOBJ3 "))
        assert member[at:at + len(source)] == source
        dump = run("pdp10-objdump", ["-h", "-r", root]).stdout
        assert "symbol=ext" in dump and "target=.bss+000001" in dump
        assert dump.count("type=7") == 7

        for base in (0o20, 0o1000, 0o777000):
            for target in (provider, archive):
                out = work / "out.dxr"
                run("dlink", ["-b", "%o" % base, "-o", out, root, target])
                w = read(out)
                # All text first, then data, then BSS. Provider is after root.
                ext = base + 3 + 7
                expected = [
                    0o254200000000, (ext + 0o777777) & MASK, 0,
                    (ext - 0o100000) & MASK, (ext + MASK) & MASK,
                    (base + 1 + 0o123456777777) & MASK,
                    (base + 3 + 2 - 0o1000001) & MASK,
                    (base + 3 + 8 + 1 - 0x10000000 - 1) & MASK,
                    base + 3 + 7, base + 3 + 1, 0o7654321,
                ]
                assert w[3:3 + len(expected)] == expected, (base, target, w, expected)
                assert w[3 + len(expected):] == [0], w
        # Only the DOBJ3 relocation requires ext: archive extraction is
        # verified above; an absent provider must not be silently ignored.
        run("dlink", ["-b", "20", "-o", work / "missing.dxr", root], False)
        # A true absolute symbol needs no rebase fixup, even in a zero-base image.
        absolute = work / "absolute.dobj"
        write(absolute, object_words(3, [0o254200000000], [0], 0,
              [symbol(1, 1, "start", 0), symbol(1, 0, "abs", 0o20)],
              [record(2, 0, 7, 0, 2, 0o777777)], 1))
        out = work / "absolute.dxr"
        run("dlink", ["-o", out, absolute])
        assert read(out)[4:] == [0o1000017, 0]
        # Unsupported output modes fail closed; do not generate a legacy
        # right-half map for a full-word load relocation.
        run("dlink", ["-o", work / "zero.dxr", root, provider], False)
        run("dlink", ["-o", work / "mres.dxr", "-R", work / "mres.dobj",
                      "-N", "pack", root, provider], False)
        assert not (work / "zero.dxr").exists()
        assert not (work / "mres.dobj").exists()
        for tool in ("p10fold", "p10objopt"):
            run(tool, [root], False)
        plan = work / "empty.plan"
        plan.write_text("", encoding="ascii")
        run("dlink", ["-b", "20", "--fold-plan", plan, "-o",
                      work / "fold.dxr", root, provider], False)

        # Independently construct malformed records, including a version
        # collision, overlap, reversed sites, and invalid anchor/index.
        bad_cases = {
            "legacy": (1, rels),
            "addr30": (2, rels),
            "kind5": (3, [record(1, 1, 5, 0, 3, 0), *rels[1:]]),
            "kind6": (3, [record(1, 1, 6, 0, 3, 0), *rels[1:]]),
            "kind0": (3, [record(1, 1, 0, 0, 3, 0), *rels[1:]]),
            "overlap": (3, [rels[0], record(1, 1, 1, 1, 0, 0), *rels[1:]]),
            "reversed": (3, [rels[1], rels[0], *rels[2:]]),
            "badsite": (3, [record(1, 2, 7, 0, 3, 0), *rels[1:]]),
            "badindex": (3, [record(1, 1, 7, 0, 4, 0), *rels[1:]]),
            "zeroindex": (3, [record(1, 1, 7, 0, 0, 0), *rels[1:]]),
            "badanchor": (3, [record(1, 1, 7, 1, 3, 0), *rels[1:]]),
            "badtarget": (3, [record(1, 1, 7, 4, 0, 0), *rels[1:]]),
            "reserved": (3, [[rels[0][0] | (1 << 18), *rels[0][1:]], *rels[1:]]),
            "reserved2": (3, [[rels[0][0], rels[0][1] | (1 << 18),
                              rels[0][2]], *rels[1:]]),
        }
        for name, (version, records) in bad_cases.items():
            obj = work / (name + ".dobj")
            write(obj, object_words(version, [0o254200000000, 0],
                                    [0] * 7, 2, syms, records, 1))
            for tool, args in (("darc", ["-o", work / "bad.darc", obj]),
                               ("pdp10-objdump", ["-r", obj]),
                               ("dlink", ["-b", "20", "-o",
                                          work / "bad.dxr", obj, provider])):
                run(tool, args, False)
        print("PASS: %d DOBJ3 consumer checks and exact linked words" % checks)


if __name__ == "__main__":
    main()
