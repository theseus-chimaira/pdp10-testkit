#!/usr/bin/env python3
"""Replay the three original emitted narrow-member address bodies."""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-narrow-slot.", dir=TMP))
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
SOURCE = ROOT / "tests/semantic/regression/gcc-stack-narrow-array-v1.c"
NAMES = {"at_char7": (7, 0, 1), "at_char8": (8, 0, 1),
         "at_uchar6": (6, 3, 0)}
COUNTS = (-37,-13,-7,-6,-5,-4,-1,0,1,3,4,5,6,7,13,37,262143,-262144,
          -34359738368,-34359738367,-34359738366,34359738365,
          34359738366,34359738367)


def main():
    print("Evidence:", WORK, flush=True)
    ymask = H["Y"]
    rows = []
    for name, (size, slot, offset) in NAMES.items():
        for y, lh, n in itertools.product((0,1,100,ymask-1,ymask),
                                           (0,0o222200), COUNTS):
            c = H["case"](name,size,slot,(y+offset)&ymask,0,n)
            c["input"] = (lh << 18) | y
            rows.append(c)
    caller = WORK / "caller.s"
    caller.write_text(H["assembly"](rows), encoding="ascii")

    def run(job):
        arch, bits, opt = job
        cell = WORK / ("%s-%d-%s" % job)
        cell.mkdir()
        asm = cell / "original.s"
        row = dict(arch=arch,bits=bits,opt=opt,runs=[],cases=len(rows))
        try:
            with (cell / "compile.log").open("w") as log:
                subprocess.run([PREFIX / "bin/pdp10-dec-none-gcc",
                    "-march="+arch,"-mlong-long-%dbit"%bits,"-"+opt,
                    "-std=c99","-fno-builtin","-fno-common","-ffreestanding",
                    "-I",ROOT/"support/gcc","-I",ROOT/"support/common",
                    "-I",ROOT/"support/include","-S",SOURCE,"-o",asm],
                    stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            text = asm.read_text()
            code = [".text"]
            for name in NAMES:
                start, end = "\n"+name+":\n", "\ncheck_"+name[3:]+":"
                if text.count(start)!=1 or text.count(end)!=1:
                    raise ValueError("missing unique address body: "+name)
                body = text.split(start)[1].split(end)[0].strip()
                code.extend([".global "+name,name+":",body])
            extracted = cell/"body.s"
            extracted.write_text("\n".join(code)+"\n",encoding="ascii")
            row["assembly_sha256"] = H["sha"](asm)
            row["body_sha256"] = H["sha"](extracted)
            for emu in ("aap","simh"):
                with (cell/(emu+".log")).open("w") as log:
                    H["guest"](PREFIX,cell,arch,bits,emu,[extracted,caller],log)
                report=(cell/emu/"typed-wrap-v142.report.txt").read_text()
                halted=("termination=HALT\n" in report if emu=="aap"
                        else "HALT instruction" in report)
                if not halted or "result=PASS\n" not in report:
                    raise ValueError("missing successful HALT: "+emu)
                row["runs"].append(emu)
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            row["error"]=str(exc)
        print(cell.name,"PASS" if len(row["runs"])==2 else "FAIL",
              row.get("error",""),flush=True)
        return row

    jobs=list(itertools.product(("base","pdp6"),(71,72),("O0","O1","O2","Os")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(run,jobs))
    (WORK/"report.json").write_text(json.dumps(dict(source_sha256=H["sha"](SOURCE),
        caller_sha256=H["sha"](caller),rows=result),indent=2)+"\n")
    passed=sum(len(r["runs"]) for r in result)
    print("%d/%d guest executions; %d pointer checks PASS" %
          (passed,2*len(jobs),passed*len(rows)))
    return int(passed!=2*len(jobs))


if __name__=="__main__":
    raise SystemExit(main())
