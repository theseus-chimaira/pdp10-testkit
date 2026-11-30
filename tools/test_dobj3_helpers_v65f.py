"""Generate native test input and expected output without invoking DAS/DLINK."""
from pathlib import Path
from runpy import run_path

h = run_path(str(Path(__file__).with_name("test-dobj3-word36-v65f.py")))
sixbit, halves, symbol, record, object_words, name_words = (
    h[k] for k in ("sixbit", "halves", "symbol", "record", "object_words", "name_words"))
MASK = (1 << 36) - 1


def fixture_header():
    # A WORD36 use of a veneer name must force archive extraction, even
    # when direct calls to that veneer may be relaxed to UUOs.
    syms = [symbol(1, 1, "start", 0), symbol(2, 0, "dsys_exit", 0)]
    rels = [record(1, 1, 7, 0, 2, 0o777777),
            record(2, 0, 7, 0, 2, -0o100000),
            record(2, 1, 7, 0, 2, MASK),
            record(2, 2, 7, 1, 1, 0o123456777777),
            record(2, 3, 7, 2, 2, -0o1000001),
            record(2, 4, 7, 3, 1, -0x10000000 - 1),
            record(2, 5, 7, 2, 7, 0),
            record(2, 6, 1, 2, 0, 1)]
    root = object_words(3, [0o254200000000, 0], [0] * 7, 2, syms, rels, 1)
    provider = object_words(1, [0], [0o7654321], 1,
                            [symbol(1, 2, "dsys_exit", 0)], [])
    names = name_words("dsys_exit")
    archive = [sixbit("DARC1 "), halves(1, 1), halves(3 + len(names), 9),
               *names, len(provider), *provider]
    rows = []
    for base in (0o20, 0o1000, 0o777000):
        ext = base + 10
        image = [0o254200000000, (ext + 0o777777) & MASK, 0,
                 (ext - 0o100000) & MASK, (ext + MASK) & MASK,
                 (base + 1 + 0o123456777777) & MASK,
                 (base + 5 - 0o1000001) & MASK,
                 (base + 12 - 0x10000000 - 1) & MASK,
                 base + 10, base + 4, 0o7654321]
        rows.append([sixbit("DXR2  ") & ~((1 << 18) - 1), halves(len(image), 3),
                     halves(3, sixbit("TX2   ") >> 18), *image, 0])
    rs = len(root) - 3 * len(rels)
    bad = [(0, sixbit("DOBJ1 ")), (0, sixbit("DOBJ2 ")),
           (rs, root[rs] | (1 << 18)),
           (rs + 1, 0), (rs + 1, 3),
           (rs, record(1, 2, 7, 0, 2, 0)[0]),
           (rs, record(1, 1, 5, 0, 2, 0)[0]),
           (rs + 3, root[rs]),
           (rs + 3, record(1, 0, 7, 0, 2, 0)[0]),
           (rs + 9 + 1, 3)]
    def array(name, values, typ="kword_t"):
        return "static %s %s[] = {%s};\n" % (
            typ, name, ", ".join("0%oUL" % n for n in values))
    def s6arg(s):
        return [len(s), *(sixbit(s[i:i+6].ljust(6)) for i in range(0, len(s), 6))]
    out = array("root_words", root) + array("archive_words", archive)
    for name, val in (("name", "DLINK"), ("out", "-O"), ("file", "OUT"),
                      ("base", "-B"), ("relax", "--DAIMOS-UUO-RELAX"),
                      ("root", "ROOT"), ("lib", "LIB"), ("zero", "0")):
        out += array("arg_" + name, s6arg(val))
    for i, val in enumerate(("20", "1000", "777000")):
        out += array("base_%d" % i, s6arg(val))
    out += "static kword_t *bases[] = {base_0, base_1, base_2};\n"
    out += "#define EXPECTED_WORDS %dU\n" % len(rows[0])
    out += "static kword_t expected[3][EXPECTED_WORDS] = {\n"
    out += ",\n".join("{" + ", ".join("0%oUL" % n for n in row) + "}" for row in rows)
    out += "\n};\n#define BAD_COUNT %dU\n" % len(bad)
    out += array("bad_offsets", [x[0] for x in bad], "unsigned int")
    out += array("bad_values", [x[1] for x in bad])
    return out
