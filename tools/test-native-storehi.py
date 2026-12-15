#!/usr/bin/env python3
"""Replay existing StoreHI printer, result and bitstream access oracles."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-storehi.", dir=TMP))
T = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-signed-storehi-exec-v681.py"))
LENGTH = ROOT / "tools/test-gcc-pdp6-signed-storehi-length-v680.py"
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
OBS = runpy.run_path(str(ROOT / "tools/test-native-physical-access.py"))
DATA, SLOT = T["DATA"], T["SLOT"]
MARK = DATA + 4
POSITIONS = ((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35))


def selected(c):
    return c["vol"] and (c["shape"] == "reg" or
        c["shape"] == "slot" and (c["a"],c["p"]) == (1,14) or
        c["code"] == 80 and c["shape"] == "constant" and c["size"] == 1)


def vectors(c, seq):
    if c["shape"] != "constant":
        return list(T["vectors"](c)), seq
    # Preserve the original constant-pointer vector subset.
    vc = dict(c, shape="reg", p=4 if c["a"] != 4 else 3)
    vv = list(T["vectors"](vc))
    assert len(vv) == 36 and "bitdata" in seq
    index = POSITIONS.index((c["size"],c["start"]))
    return vv[index::9], seq.replace("bitdata","0%o" % DATA)


def require_halt(directory, emulator):
    report = (directory / emulator / "typed-wrap-v142.report.txt").read_text()
    halted = ("termination=HALT\n" in report if emulator == "aap"
              else "HALT instruction" in report)
    if not halted or "result=PASS\n" not in report:
        raise ValueError("missing successful HALT: " + emulator)


def run(job, observer):
    opt, bits, index, c, seq = job
    cell = WORK / ("%s-%d-%03d" % (opt,bits,index))
    cell.mkdir()
    row = dict(opt=opt,bits=bits,index=index,runs=[],negative_runs=[])
    try:
        vv, seq = vectors(c,seq)
        observe = (c["code"] == 80 and (c["shape"] != "constant" or c["a"] == 1))
        # The original V1243 oracle watches the six register cases,
        # one slot case, and the three AC1 constant-bit cases.
        marked = (" setom 0%o\n" % MARK + seq + "\n setzm 0%o" % MARK) if observe else seq
        src = cell / "oracle.s"
        src.write_text(T["harness"](marked,vv,False),encoding="ascii")
        row["checks"] = len(vv)
        for emu in ("aap","simh"):
            with (cell / (emu+".log")).open("w") as log:
                H["guest"](PREFIX,cell,"pdp6",bits,emu,[src],log)
            require_halt(cell,emu)
            row["runs"].append(emu)
        # Ensure the fixed oracle data and marker do not overlap image
        # storage. The existing guest map includes the final BSS symbols.
        aap = cell / "aap"
        addr = {k:int(v,8) for k,v in (l.split() for l in
            (aap/"typed-wrap-v142.map").read_text().splitlines())}
        assert max(addr.values()) < DATA
        _,sizes,_ = struct.unpack("<3Q",(aap/"typed-wrap-v142.dxr").read_bytes()[:24])
        assert 0o1000+(sizes>>18)+(sizes&0o777777) <= DATA
        if observe:
            groups = OBS["watch"](observer,cell,addr,MARK,DATA,DATA+16,cell/"watch.log")
            assert len(groups) == len(vv)
            starts = [c["start"]]*len(vv) if c["shape"]=="constant" else [
                POSITIONS[i%9][1] if POSITIONS[i%9][0]==1 else None
                for i in range(len(vv))]
            actual = [g for g,s in zip(groups,starts) if s is not None]
            expected = [([(SLOT,1,0)] if c["shape"]=="slot" else [])+
                [(DATA+(s+k)//36,1,1) for k in range(16)]
                for s in starts if s is not None]
            OBS["compare"](actual,expected)
            row["intervals"] = len(actual)
            row["requests"] = sum(map(len,actual))
        if c["shape"]=="reg" and (c["a"],c["p"])==(1,4):
            neg = cell/"negative"
            neg.mkdir()
            src = neg/"oracle.s"
            src.write_text(T["harness"](seq,vv[:1],True),encoding="ascii")
            for emu in ("aap","simh"):
                with (neg/(emu+".log")).open("w") as log:
                    H["guest"](PREFIX,neg,"pdp6",bits,emu,[src],log,expected=(1,1))
                require_halt(neg,emu)
                row["negative_runs"].append(emu)
        row["status"]="PASS"
    except (OSError,ValueError,AssertionError,subprocess.SubprocessError) as e:
        row.update(status="FAIL",error=repr(e))
    print(cell.name,row["status"],row.get("error",""),flush=True)
    return row


def main():
    print("Evidence:",WORK,flush=True)
    cc=Path(subprocess.check_output([PREFIX/"bin/pdp10-dec-none-gcc",
        "-print-prog-name=cc1"],text=True).strip()).resolve()
    identity=H["sha"](cc)
    jobs=[]
    lengths={}
    for opt in ("O2","Os"):
        printer=WORK/("printer-"+opt)
        report=printer.with_suffix(".json")
        subprocess.run([sys.executable,LENGTH,"--prefix",PREFIX,
            "--work",printer,"--output",report,"--cc1-sha256",identity,
            "--opt",opt],check=True)
        d=json.loads(report.read_text())
        assert d["cases"]==720 and not d["errors"] and not d["rejected"] and not d["deviations"]
        lengths[opt]=H["sha"](report)
        for bits in (71,72):
            profiles={q["profile"]:{x["index"]:x for x in q["results"]} for q in d["profiles"]}
            for i,c in enumerate(d["rows"]):
                if not selected(c):
                    continue
                name="seq-%03d.s"%i
                f=printer/("pdp6-%d"%bits)/name
                assert H["sha"](f)==profiles["pdp6-%d"%bits][i]["sequence_sha256"]
                if c["code"]==80:
                    g=printer/("base-%d"%bits)/name
                    assert H["sha"](f)==H["sha"](g)==profiles["base-%d"%bits][i]["sequence_sha256"]
                jobs.append((opt,bits,i,c,f.read_text()))
    ob=WORK/"observer"
    ob.mkdir()
    exe,model=OBS["OBS"]["observer"](ob,canonical=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda j:run(j,exe),jobs))
    (WORK/"report.json").write_text(json.dumps(dict(cc1_sha256=identity,
        length_reports=lengths,observer=model,rows=rows),indent=2)+"\n")
    passed=sum(r["status"]=="PASS" for r in rows)
    print("%d/%d cells PASS; %d positive checks; %d negative runs; %d marked intervals; %d requests"%
        (passed,len(rows),sum(r.get("checks",0)*len(r["runs"]) for r in rows),
         sum(len(r["negative_runs"]) for r in rows),
         sum(r.get("intervals",0) for r in rows),sum(r.get("requests",0) for r in rows)))
    return int(passed!=len(rows))


if __name__=="__main__":
    raise SystemExit(main())
