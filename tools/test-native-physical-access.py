#!/usr/bin/env python3
"""Replay existing physical-word observers on the selected toolchain.

Use the original AAP request-pulse observer and C value oracles.
Historical comparison reports are not rewritten.
"""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "tests/semantic/regression"
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-physical-access.", dir=TMP))
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
OBS = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-packed-transactions-v202.py"))
SOURCES = {
    "crossword": "gcc-pdp6-crossword-observer-v1540.c",
    "grid": "gcc-pdp6-mixed-grid-observer-v1186.c",
    "halfword": "gcc-pdp6-volatile-halfword-origin-v1930.c",
    "wide": "gcc-wide-bitfield-watch-v1467.c",
}
BASELINE = ROOT / "refs/physical-access/wide-insert-traces.json"


def compile_source(source, output, arch, bits, opt):
    with output.with_suffix(".compile.log").open("w") as log:
        subprocess.run([PREFIX / "bin/pdp10-dec-none-gcc",
            "-march=" + arch, "-mlong-long-%dbit" % bits, "-" + opt,
            "-std=c99", "-fno-builtin", "-fno-common", "-ffreestanding",
            "-I", ROOT / "support/gcc", "-I", ROOT / "support/common",
            "-S", source, "-o", output], stdout=log, stderr=subprocess.STDOUT,
            check=True, timeout=60)


def body(text, name):
    match = re.search(r"^" + re.escape(name) +
        r":\n(.*?)(?=^[A-Za-z_$][\w$%]*:|^\s*\.(?:data|bss|text|globl)\b|\Z)",
        text, re.M | re.S)
    if not match:
        raise ValueError("missing accessor " + name)
    labels = {}
    return re.sub(r"%L\d+", lambda m: labels.setdefault(m[0], "%L" + str(len(labels))),
                  match[1].strip())


def exact_accessors(asm, ref, names):
    a, b = asm.read_text(), ref.read_text()
    for name in names:
        if body(a, name) != body(b, name):
            raise ValueError("accessor mismatch: " + name)


def watch(exe, cell, addr, marker, start, second, path):
    env = dict(os.environ, WATCH202_S="%o" % start, WATCH202_P="%o" % second,
               WATCH202_M="%o" % marker)
    with path.open("w") as log:
        subprocess.run([exe, cell / "aap/typed-wrap-v142-batch.txt"],
                       env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=90)
    text = path.read_text()
    if "P10RUN_STOP_V1 HALT" not in text or not all(
        "P10RUN_WORD_V1 %d %06o 000000000000" % (i, addr[k]) in text
        for i,k in enumerate(("__test_exit", "fail_id"))):
        raise ValueError("observer guest result")
    seen, current = [], None
    for line in text.splitlines():
        if not line.startswith("WATCH202 "):
            continue
        m = re.fullmatch(r"WATCH202 ([0-7]{6}) ([01]) ([01])", line)
        if not m:
            raise ValueError("malformed watch event")
        a,r,w = int(m[1],8),int(m[2]),int(m[3])
        if a == marker:
            if not w:
                raise ValueError("marker not a write")
            if current is None:
                current = []
            else:
                seen.append(current)
                current = None
        elif current is not None:
            current.append((a,r,w))
    if current is not None:
        raise ValueError("unclosed marker")
    return seen


def compare(seen, expected):
    if len(seen) != len(expected):
        raise ValueError("interval count %d != %d" % (len(seen),len(expected)))
    for i, (actual, want) in enumerate(zip(seen, expected)):
        if want is not None and actual != want:
            raise ValueError("interval %d: %s != %s" % (i, actual, want))


def scalar_checks(name, opt, exe, cell, addr):
    if name == "crossword":
        base, marker = addr["watch_scalar"], addr["phase_v1540"]
        groups = watch(exe,cell,addr,marker,base,base,cell/"watch.log")
        seen = [[(a-base,r,w) for a,r,w in g if base <= a < base+4] for g in groups]
        expected = []
        for _, width, origin in itertools.product(range(9),(9,18,27),range(4)):
            first = (width+origin*9)//36
            last = (width+origin*9+35)//36
            seq = [q for a in range(first,last+1) for q in (
                ((a,1,0),(a,0,1)) if first!=last else ((a,0,1),))]
            expected.extend([None if opt=="Os" else seq,seq])
    elif name == "grid":
        base, marker = addr["g"], addr["phase_v1186"]
        groups = watch(exe,cell,addr,marker,base,base+8,cell/"watch.log")
        seen = [[(a-base,r,w) for a,r,w in g if base <= a < base+16] for g in groups]
        expected = []
        for _, i, j in itertools.product(range(14),range(2),range(4)):
            bit = 288*i+36+54*j+32
            expected.append([q for a in range(bit//36,(bit+17)//36+1)
                             for q in ((a,1,0),(a,0,1))])
    else:
        seen = watch(exe,cell,addr,addr["phase"],addr["watch_scalar"],
                     addr["watch_pair"],cell/"watch.log")
        expected = []
        for _, i in itertools.product(range(7),range(4)):
            for field,pos in (("watch_scalar",81+63*i),("watch_pair",117+99*i)):
                expected.append([(addr[field]+j,1,0)
                                 for j in range(pos//36,(pos+17)//36+1)])
    compare(seen,expected)
    return seen


def wide_checks(exe, cell, addr, bits, arch, shapes, order, baseline):
    targets = {name:addr[name+"_obj"] for name in shapes}
    words = {v+i:(k,i) for k,v in targets.items() for i in (0,1)}
    if len(words)!=40:
        raise ValueError("overlapping wide objects")
    todo, groups, n = set(targets), [None]*len(order), 0
    while todo:
        start = min(targets[k] for k in todo)
        first = {k for k in todo if start<=targets[k] and targets[k]+1<start+9}
        todo -= first
        second = min((targets[k] for k in todo),default=0o777700)
        extra = {k for k in todo if second<=targets[k] and targets[k]+1<second+13}
        todo -= extra
        selected = first|extra
        seen = watch(exe,cell,addr,addr["phase"],start,second,
                     cell/("watch-%02d.log"%n))
        n += 1
        if len(seen)!=len(order):
            raise ValueError("wide marker count")
        for i,(name,events) in enumerate(zip(order,seen)):
            events = [list(words[a])+[r,w] for a,r,w in events
                      if a in words and words[a][0] in selected]
            if any(e[0]!=name for e in events):
                raise ValueError("unexpected watched object")
            if name in selected:
                if not events or groups[i] is not None:
                    raise ValueError("missing or duplicate wide access")
                groups[i] = events
            elif events:
                raise ValueError("unexpected wide access")
    compare(groups,baseline["groups"][str(bits)+"-"+arch])
    return groups


def main():
    print("Evidence:",WORK,flush=True)
    ob = WORK/"observer"
    ob.mkdir()
    exe,model = OBS["observer"](ob,canonical=True)
    baseline = json.loads(BASELINE.read_text())
    if H["sha"](REG/SOURCES["wide"]) != baseline["fixture_sha256"]:
        raise ValueError("wide oracle fixture identity")
    shapes = [(name,body.count("PAIR(")) for name,body in re.findall(
        r"static const struct vector (\w+)_vectors\[\] = \{(.*?)\};",
        (REG/SOURCES["wide"]).read_text(),re.S)]
    order = [name for name,n in shapes for _ in range(n)]
    if len(shapes)!=20 or len(order)!=160:
        raise ValueError("wide oracle shape count")
    jobs = [(name,arch,bits,opt) for name in SOURCES
            for arch,bits,opt in itertools.product(("base","pdp6"),(71,72),
            ("O1","O2","Os") if name in ("crossword","grid") else ("Os",))]
    def run(job):
        name,arch,bits,opt = job
        cell = WORK/("%s-%s-%d-%s"%job)
        cell.mkdir()
        row = dict(fixture=name,arch=arch,bits=bits,opt=opt,runs=[])
        try:
            asm=cell/"probe.s"
            compile_source(REG/SOURCES[name],asm,arch,bits,opt)
            if name in ("crossword","wide"):
                ref=cell/"reference.s"
                compile_source(REG/("gcc-pdp6-ac0-crossword-v186.c" if name=="crossword"
                                    else "gcc-wide-bitfield-words-v60b.c"),ref,arch,bits,opt)
                names = ["%s_%d"%(p,i) for i in (1,2,3) for p in ("write","vwrite")] if name=="crossword" else [k+"_set" for k,_ in shapes]
                exact_accessors(asm,ref,names)
                row["exact_accessors"]=len(names)
            if name=="halfword":
                for fn in ("get_s","get_p","arg_s","arg_p"):
                    b=body(asm.read_text(),fn)
                    if not re.search(r"lsh .*033\(",b) or re.search(r"\bldb\b",b):
                        raise ValueError("halfword origin lowering: "+fn)
            for emu in ("aap","simh"):
                with (cell/(emu+".log")).open("w") as log:
                    # The halfword fixture owns __test_exit itself.
                    startup = ROOT/"support/crt0.s" if name=="halfword" else None
                    H["guest"](PREFIX,cell,arch,bits,emu,[asm],log,startup=startup)
                report=(cell/emu/"typed-wrap-v142.report.txt").read_text()
                if "result=PASS\n" not in report or (
                    "termination=HALT\n" if emu=="aap" else "HALT instruction") not in report:
                    raise ValueError("missing successful HALT "+emu)
                row["runs"].append(emu)
            addr={k:int(v,8) for k,v in (l.split() for l in
                  (cell/"aap/typed-wrap-v142.map").read_text().splitlines())}
            groups = wide_checks(exe,cell,addr,bits,arch,[k for k,_ in shapes],order,baseline) if name=="wide" else scalar_checks(name,opt,exe,cell,addr)
            row.update(status="PASS",groups=groups,intervals=len(groups),
                       requests=sum(map(len,groups)),assembly_sha256=H["sha"](asm))
        except (OSError,ValueError,KeyError,subprocess.SubprocessError) as e:
            row.update(status="FAIL",error=str(e))
        print(cell.name,row["status"],row.get("error",""),flush=True)
        return row
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(run,jobs))
    (WORK/"report.json").write_text(json.dumps(dict(observer=model,
        sources={s:H["sha"](REG/s) for s in SOURCES.values()},
        baseline_sha256=H["sha"](BASELINE),rows=rows),indent=2)+"\n")
    print("%d/%d cells PASS; %d guest executions; %d intervals; %d requests"%
        (sum(r["status"]=="PASS" for r in rows),len(rows),
         sum(len(r["runs"]) for r in rows),sum(r.get("intervals",0) for r in rows),
         sum(r.get("requests",0) for r in rows)))
    return int(any(r["status"]!="PASS" for r in rows))


if __name__=="__main__":
    raise SystemExit(main())
