#!/usr/bin/env python3
"""Recount v281 traces, including operandless instructions, and rebind v283.

Use the exact measured printer byte ranges. Reject unpaired or nested
boundaries rather than attributing another printer's words to this one.
Retain object identity and distinguish safe bounds from underestimates.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

OLD = '373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'
NEW = 'f3194c8c93d4e6e65018359ee1cbd520c6977687254c3dce62d15c33996a2200'
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')
ROOT = Path(__file__).resolve().parents[1]
ANCHOR = '2e3ebc41de59d8b7d8a78a1ebeae2fdfd645c82948a8e983200bf8c378da9816'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def instructions(seq):
    """Count inline words, including TRNA and other operandless opcodes.

    This is the emitted instruction-only domain, not a general assembler
    source parser. Accept only known zero-width internal byte-pointer
    labels; reject directives or unknown line structure.
    Literals in brackets are not inline words.
    """
    out = []
    for line in seq.decode('ascii').splitlines():
        text = line.split(';', 1)[0].strip()
        if not text or re.fullmatch(r'%LBP[NDL][0-9]+:', text):
            continue
        require(re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:\s+.*)?', text) is not None,
                'unexpected printer text: ' + text)
        out.append(text)
    return out


def trace(d):
    asm = (d / 'oracle.s').read_bytes()
    start = None
    rows = []
    for line in (d / 'trace.log').read_text().splitlines():
        if line.startswith('START '):
            require(start is None, 'nested printer boundary')
            start = list(map(int, line.split()[1:]))
            require(len(start) == 7, 'start fields')
        elif line.startswith('END '):
            end = list(map(int, line.split()[1:]))
            require(start is not None and end[:2] == start[:2], 'unpaired printer boundary')
            require(0 <= start[2] <= end[2] <= len(asm), 'byte range')
            inst = instructions(asm[start[2]:end[2]])
            rows.append(dict(uid=start[0], code=start[1], length=start[3],
                             final_length=start[4], variable=start[5],
                             alternative=start[6], emitted=len(inst),
                             instructions=inst))
            start = None
    require(start is None, 'unfinished printer boundary')
    return rows


def tally(rows):
    return Counter((r['code'], r['length'], r['final_length'], r['emitted'])
                   for r in rows if r['final_length'] != r['emitted'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('baseline-work', 'baseline-report', 'prefix', 'work', 'output'):
        ap.add_argument('--' + key, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir()
    manifest = ROOT / 'manifests/PDP6-GCC-FINAL-LENGTH-20261207-V281.json'
    require(sha(manifest) == ANCHOR, 'v281 manifest')
    m = json.loads(manifest.read_text())
    require(sha(a.baseline_report) == m['report_sha256'], 'v281 report')
    base = json.loads(a.baseline_report.read_text())
    require(base['cc1_sha256'] == OLD and base['calls'] == 12576, 'baseline extent')
    cc = a.prefix / LIB
    require(sha(cc) == NEW, 'candidate compiler')
    require(instructions(b'\ttrna\n%LBPN0:\n\tjfcl\t; comment\n\tmove 1,2\n') == ['trna', 'jfcl', 'move 1,2'], 'operandless regression')
    for malformed in (b'.word 0\n', b'label:\n'):
        try:
            instructions(malformed)
        except ValueError:
            pass
        else:
            raise ValueError('noninstruction accepted')
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(key, None)

    def task(pr):
        name = pr['id'].split(':', 1)[1]
        old = a.baseline_work / name
        d = a.work / name
        d.mkdir()
        result = dict(id=pr['id'], status='FAIL')
        try:
            require(pr['status'] == 'PASS', 'original profile incomplete')
            for filename, key in (('oracle.s','asm_sha256'), ('trace.log','log_sha256'), ('boundaries.json','boundary_sha256')):
                require(sha(old / filename) == pr[key], 'baseline ' + filename)
            before = trace(old)
            historical = json.loads((old / 'boundaries.json').read_text())
            require(len(before) == len(historical) == pr['calls'], 'original call count')
            for b, h in zip(before, historical):
                require(all(b[k] == h[k] for k in ('uid','code','length','final_length','variable','alternative')), 'historical boundary drift')
                require([i for i in b['instructions'] if re.search(r'\s',i)] == h['instructions'], 'old parser projection')
            (d / 'baseline-boundaries.json').write_text(json.dumps(before, sort_keys=True) + '\n')
            for filename in ('oracle.c','trace.gdb'):
                (d / filename).write_bytes((old / filename).read_bytes())
            with (d / 'trace.log').open('wb') as log:
                subprocess.run(['gdb','-nx','-batch','-x','trace.gdb',cc],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
            require('exited normally' in (d / 'trace.log').read_text(), 'candidate completion')
            after = trace(d)
            (d / 'boundaries.json').write_text(json.dumps(after, sort_keys=True) + '\n')
            require(len(after) == len(before), 'candidate call count')
            for b,n in zip(before,after):
                require(all(b[k] == n[k] for k in ('uid','code','alternative','instructions','emitted')), 'changed printer call: ' + str((b,n)))
                if n['code'] in (117,212):
                    require(n['length'] == n['final_length'] == 2 and n['emitted'] <= 2, 'length repair')
                else:
                    require(n['length'] == b['length'] and n['final_length'] == b['final_length'], 'unrelated length drift')
            for tag, src in (('old',old/'oracle.s'),('new',d/'oracle.s')):
                subprocess.run([a.prefix/'bin/das','-c','-o',d/(tag+'.dobj'),src],env=env,check=True,timeout=60)
            require(sha(d/'old.dobj') == sha(d/'new.dobj'), 'object delta')
            result.update(status='PASS',calls=len(after),old_mismatches=sum(tally(before).values()),new_mismatches=sum(tally(after).values()),old_under=sum(r['final_length']<r['emitted'] for r in before),new_under=sum(r['final_length']<r['emitted'] for r in after),object_sha256=sha(d/'new.dobj'),boundary_sha256=sha(d/'boundaries.json'),baseline_boundary_sha256=sha(d/'baseline-boundaries.json'),log_sha256=sha(d/'trace.log'))
        except Exception as exc:
            result['error']=str(exc)
        print(name,result['status'],result.get('new_mismatches',result.get('error')),flush=True)
        return result

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        profiles=list(pool.map(task,base['profiles']))
    report=dict(schema='gcc-pdp6-length-rebind-v283',cc1_sha256=NEW,old_cc1_sha256=OLD,script_sha256=sha(__file__),parent_sha256=ANCHOR,profiles=profiles,source_complete=False,deployment_ready=False)
    old_groups=Counter();new_groups=Counter()
    for p in profiles:
        if p['status']=='PASS':
            d=a.work/p['id'].split(':',1)[1]
            old_groups.update(tally(json.loads((d/'baseline-boundaries.json').read_text())))
            new_groups.update(tally(json.loads((d/'boundaries.json').read_text())))
    for tag,groups in (('old',old_groups),('new',new_groups)):
        report[tag+'_groups']=[dict(code=c,default_length=b,final_length=f,emitted=e,count=n) for (c,b,f,e),n in sorted(groups.items())]
    for key in ('calls','old_mismatches','new_mismatches','old_under','new_under'):
        report[key]=sum(p.get(key,0) for p in profiles)
    require(sha(cc)==NEW,'compiler drift')
    with a.output.open('x') as out:
        json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    require(all(p['status']=='PASS' for p in profiles),'failed profiles retained')
    require((report['calls'],report['old_mismatches'],report['new_mismatches'],report['old_under'],report['new_under'])==(12576,283,113,170,0),'unexpected totals')
    print('PASS 12576 calls, 24 exact objects, 283 -> 113 final differences, 170 -> 0 underestimates',flush=True)


if __name__=='__main__':
    main()
