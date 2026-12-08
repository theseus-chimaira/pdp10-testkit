#!/usr/bin/env python3
"""Compare actual QI printer lengths against -dp annotations, including
metadata-bearing and history-dependent memory operands."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json
from pathlib import Path
import re,subprocess
ROOT=Path(__file__).resolve().parents[1]
FIXTURES=('gcc-pdp6-packed-mixed-byte-v194','gcc-packed-record-byte-position-v48d',
          'gcc-pdp6-scalar-domain-v172','gcc-pdp6-packed-param-array-v189',
          'gcc-native-narrow-index-v61a','gcc-packed-qi-array-v1')
ROOTS=('LDBzqi','LDBEqi_sequence','LDBqi','DPBqi')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def scan(text):
    # -dp annotates the first instruction, including when a C printer
    # emits a sequence. End the block at the next annotation or label.
    matches=[];current=None
    for line in text.splitlines():
        m=re.search(r';\s+(\d+)\s+([^/\t ]+)(?:/\d+)?\s+\[length = (\d+)\]',line)
        inst=bool(re.match(r'^\s+[a-zA-Z][a-zA-Z0-9]*\s',line))
        if m or line.strip().endswith(':') or not inst:
            if current:matches.append(current);current=None
        if m and m[2].lstrip('*') in ROOTS:
            current=dict(uid=int(m[1]),root=m[2].lstrip('*'),length=int(m[3]),instructions=[])
        if current and inst:current['instructions'].append(line.split(';',1)[0].strip())
    if current:matches.append(current)
    for x in matches:x['emitted']=len(x['instructions'])
    return matches
def main():
    a=argparse.ArgumentParser()
    for n in ('prefix','work','output'):a.add_argument('--'+n,type=Path,required=True)
    a.add_argument('--cc1-sha256',required=True)
    a.add_argument('--previous-report',type=Path)
    a.add_argument('--fixture',action='append',choices=FIXTURES)
    args=a.parse_args();args.work.mkdir()
    cc=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    assert sha(cc)==args.cc1_sha256
    prior={}
    if args.previous_report:
        p=json.loads(args.previous_report.read_text())
        assert p['cc1_sha256']==args.cc1_sha256
        prior={r['cell']:r for r in p['rows']}
    jobs=[(f,b,o) for f in (args.fixture or FIXTURES) for b in (71,72) for o in ('O0','O2')]
    def task(t):
        f,b,o=t;d=args.work/('%s-%d-%s'%t);d.mkdir()
        src=ROOT/'tests/semantic/regression'/(f+'.c')
        dst=d/'oracle.s'
        if d.name in prior:
            q=prior[d.name];old=args.previous_report.with_suffix('')/d.name/'oracle.s'
            assert sha(src)==q['source_sha256'] and sha(old)==q['assembly_sha256']
            dst.write_bytes(old.read_bytes())
            assert scan(dst.read_text())==q['rows']
            return q
        if f=='gcc-packed-record-byte-position-v48d':
            hist=Path.home()/'tmp/gcc-narrow-v260.K6vwgP5M/natural-v260'/('main-candidate-%d-pdp6-%s-%s'%(b,o,f))
            cmd=json.loads((hist/'command.json').read_text())
            assert (hist/'oracle.c').read_text().rstrip()==src.read_text().rstrip()+'\n\nint fail_id;'
            cmd[0]=str(cc)
            (d/'oracle.c').write_bytes(src.read_bytes())
            cmd+=['-dp']
        else:
            cmd=[cc,'-quiet','-march=pdp6','-mlong-long-%dbit'%b,'-'+o,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-dp',src,'-o',dst]
        with (d/'compile.log').open('w') as log:
            subprocess.run(cmd,cwd=d,stdout=log,stderr=log,check=True)
        rows=scan(dst.read_text())
        return dict(cell=d.name,fixture=f,bits=b,opt=o,source_sha256=sha(src),assembly_sha256=sha(dst),rows=rows)
    def collect(t):
        try:return task(t),None
        except Exception as e:return None,dict(cell=str(t),error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,jobs))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-byte-natural-context-v277',cc1_sha256=args.cc1_sha256,script_sha256=sha(Path(__file__)),rows=rows,errors=errors,
           cases=sum(len(r['rows']) for r in rows),deviations=sum(x['length']!=x['emitted'] for r in rows for x in r['rows']))
    with args.output.open('x') as out:json.dump(p,out,sort_keys=True,indent=2);out.write('\n')
    print('COMPLETE',len(rows),'cells',p['cases'],'annotations',p['deviations'],'deviations',len(errors),'errors')
if __name__=='__main__':main()
