#!/usr/bin/env python3
"""Replay the remaining four failed generic scalar range shapes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'workdir/phase-g-coverage-v300'
CC_HASH='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==CC_HASH,'compiler')
    prior=OLD/'results-v300.jsonl';old_hash=sha(prior)
    records=[json.loads(l) for l in prior.read_text().splitlines()]
    targets=[r for r in records if r['phase']=='direct-scalar' and r['status']=='FAIL' and r['row']['code'] in (20,21)]
    require(len(targets)==4,'extent')
    S=runpy.run_path(str(OLD/'scalar-r2-v300.py'))
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
    L,C,guest=V['L'],V['C'],V['guest']
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    tasks=[];probes=[]
    rows=[r['row'] for r in targets]
    for bits in (71,72):
        d=a.work/('printer-%d'%bits);d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x){return x<<3;}\n')
        (d/'probe.gdb').write_text(S['probe'](rows).replace('-mlong-long-71bit','-mlong-long-%dbit'%bits))
        with (d/'gdb.log').open('xb') as f:
            p=subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=240)
        log=(d/'gdb.log').read_text();marks=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(p.returncode==0 and 'DONE' in log and 'ERROR ' not in log and len(marks)==4,'probe')
        for i,code,alt,length in marks:
            seq=(d/('seq-%03d.s'%i)).read_text()
            require(code==rows[i]['code'] and alt==rows[i]['alt'] and len(seq.splitlines())==length,'length/recognition')
            text,vec=S['harness'](rows[i],seq)
            # Convert the old per-vector status words into a single
            # independent test result without skipping any vector.
            needle=' move 17,saved_sp\n setzm fail_id\n setz 1,\n popj 17,'
            require(text.count(needle)==1,'oracle tail')
            check=' move 17,saved_sp\n setzm fail_id\n'
            for v in vec:
                n=v['id']
                check+=' skipe 0,case_%d\n movem 0,fail_id\n'%n
            check+=' setz 1,\n skipe fail_id\n movei 1,1\n popj 17,'
            text=text.replace(needle,check)
            tasks.append((bits,targets[i]['id'],text,len(vec)))
        probes.append(dict(bits=bits,cases=4,script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log')))
    def execute(t):
        bits,ident,text,n=t;d=a.work/('%d-%s'%(bits,ident));d.mkdir()
        r=dict(bits=bits,id=ident,status='FAIL',checks=n)
        try:
            src=d/'oracle.s';src.write_text(text);objs=[]
            for i,f in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,f],d/('%d-as.log'%i),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
            r.update(status='PASS',source_sha256=sha(src),objects=[sha(f) for f in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        print(bits,ident,r['status'],r.get('error',''),flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(execute,tasks))
    require(sha(prior)==old_hash and sha(cc)==CC_HASH,'input drift')
    report=dict(schema='gcc-pdp6-scalar-range-repair-v303',cc1_sha256=CC_HASH,script_sha256=sha(__file__),original_results_sha256=old_hash,
                probes=probes,rows=out,passed=sum(r['status']=='PASS' for r in out),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    require(report['passed']==8,'failed tests retained')
    print('PASS 8 groups, 16 model outcomes',flush=True)


if __name__=='__main__':main()
