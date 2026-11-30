#!/usr/bin/env python3
"""Check explicit WORD36 emission, object ordering, and exact linked words."""
import os
from pathlib import Path
from runpy import run_path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
H = run_path(str(ROOT / "tools/test-dobj3-word36-v65f.py"))
sixbit, record, read = (H[k] for k in ("sixbit", "record", "read"))
MASK = (1 << 36) - 1
PREFIX = Path(os.environ["PDP10_PREFIX"])
DAS = Path(os.environ.get("DAS_BIN") or PREFIX / "bin/das")
LINK = Path(os.environ.get("DOBJ3_TOOLS") or PREFIX / "bin") / "dlink"
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)

source = """.text
.globl start
.entry start
start: .word %WORD36(ext,0777777)
.data
d: .word %WORD36(start,-1)
.word %WORD36(ext,-0x10000000-1)
.text
.word %WORD36(d,0777777777777)
move 1,[%WORD36(ext,1)]
.data
.long %WORD36(d,2), %WORD36(4,5)
.bss
b: .block 1
"""

with tempfile.TemporaryDirectory(prefix="das-word36-v65g.", dir=TMP) as d:
    work = Path(d)
    src, obj = work / "probe.s", work / "probe.dobj"
    provider = work / "ext.s"
    provider.write_text(".text\n.globl ext\next: .word 0\n", encoding="ascii")
    def run(args, ok=True):
        p = subprocess.run(list(map(str, args)), cwd=work,
                           capture_output=True, timeout=30)
        assert (p.returncode == 0) == ok, (args, p.stdout, p.stderr)
    run([DAS, "-F", "-C", "-O", work/"ext.dobj", provider])
    src.write_text(source, encoding="ascii")
    for mode in (["-F"], []):
        run([DAS, *mode, "-C", "-O", obj, src])
        w = read(obj)
        assert w[0] == sixbit("DOBJ3 ")
        assert w[1] == (4 << 18) + 4
        assert w[2] >> 18 == 1
        assert w[3] >> 18 == 7
        # Resolve external symbol's index independently from its name.
        pos, ext = 13, None
        for i in range(w[2] & 0o777777):
            n = (w[pos] >> 18) & 63
            name = "".join(chr((x >> sh) & 511)
                           for x in w[pos+2:pos+2+(n+3)//4]
                           for sh in (27,18,9,0))[:n]
            if name == "ext":
                ext = i+1
            pos += 2+(n+3)//4
        assert ext is not None
        expected = [record(1,0,7,0,ext,0o777777),
                    record(1,1,7,2,0,-1),
                    record(1,2,1,1,0,3),
                    record(1,3,7,0,ext,1),
                    record(2,0,7,1,0,-1),
                    record(2,1,7,0,ext,-0x10000000-1),
                    record(2,2,7,2,0,2)]
        assert w[pos:] == [v for r in expected for v in r], w[pos:]
        for base in (0o20,0o1000,0o777000):
            out = work/"out.dxr"
            run([LINK, "-b", "%o"%base, "-o", out, obj, work/"ext.dobj"])
            words = read(out)
            assert words[3:12] == [(base+4+0o777777)&MASK,
                                  base+4, 0o200040000000+base+3,
                                  base+5, 0, base-1,
                                  (base+4-0x10000000-1)&MASK,
                                  base+7, 9], words
    for expr in ("%WORD36(ext,ext)", "%WORD36(ext,)", "%WORD36(,1)",
                 "%WORD36(ext,1,2)", "%WORD36(ext,1) garbage"):
        src.write_text(".text\n.word "+expr+"\n", encoding="ascii")
        run([DAS,"-F","-C","-O",obj,src], False)
    src.write_text(".text\nstart: .word %WORD36(start,1)\n", encoding="ascii")
    run([DAS,"-F","-O",obj,src],False)
    for text in (".word %GADDR(1,ext)\n.word %WORD36(ext,1)",
                 ".word %WORD36(ext,1)\n.word %GADDR(1,ext)"):
        src.write_text(".text\n"+text+"\n",encoding="ascii")
        run([DAS,"-F","-C","-O",obj,src],False)
    src.write_text(".text\nstart: .word start+1\n",encoding="ascii")
    run([DAS,"-F","-C","-O",obj,src])
    assert read(obj)[0] == sixbit("DOBJ1 ")
print("PASS: WORD36 exact records, six linked images, eight rejection checks, DOBJ1 compatibility")
