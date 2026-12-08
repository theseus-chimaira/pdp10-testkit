#!/usr/bin/env python3
"""Replay the non-KA10 FP hook controls and verify actual emitted objects."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD=Path.home()/'tmp/gcc-rebind-v261.pjln2ird/gcc-pdp6-floating-price-hooks-v116.l1qm5qpk'
PARENT='389b561518d15298077a2a04bd81bb677c8d91a29f429d97727179423cc0dc8b'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-PRODUCER-FLOATING-RUNTIME-REBIND-20261207-V307.json'
    require(sha(p)==PARENT,'parent');parent=json.load(p.open())
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==parent['cc1_sha256'],'compiler')
    require(sha(OLD/'hooks-v116.json')=='88e06f1f6ca944adfe6f1c5b2f7be566269d21edbd8566a63796020a16d994f9','historical hooks')
    p=M/'PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(p)=='2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445','image reference')
    refs={r['cell']:r for r in json.load(p.open())['hook_rows']}
    import re
    from collections import Counter
    F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
    O,T=F['O'],F['T']
    trace=Path.home()/'tmp/gcc-runtime-v221.7VFGSCf8/host-r2-v221/trace-v221'
    require(sha(trace)=='22258e722093b8b7450398c460a1230c2633ffb9cfae6911c0d3e61291530035','trace binary')
    oldprefix=Path((ROOT/'workdir/phase-g-coverage-v287-path.txt').read_text().strip())/'prefix-v287'
    oldcc=oldprefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(oldcc)=='20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75','v287 compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    require(Path(subprocess.check_output([a.prefix/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc.resolve(),'driver')
    rows=[r for r in json.load((OLD/'hooks-v116.json').open()) if r['arch']!='ka10']
    # Preserve the inactive tune=ka10 controls on the PDP-6 target:
    # these do not execute or integrate a later CPU.
    require(len(rows)==14,'profile extent')
    def task(r):
        name='%s-%s-%s-%d'%(r['arch'],r['tune'],r['opt'],r['bits'])
        d=a.work/name;d.mkdir();s=OLD/name
        out=dict(cell=name,status='FAIL')
        try:
            for n in ('natural-v116.c','trace-v116.gdb','synthetic-v116.c','synthetic-v116.gdb'):
                (d/n).write_bytes((s/n).read_bytes())
            for stem,script in (('trace','trace-v116.gdb'),('synthetic','synthetic-v116.gdb')):
                with (d/(stem+'.log')).open('xb') as f:
                    subprocess.run(['gdb','-nx','-batch','-x',script,cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            log=(d/'trace.log').read_text()
            require('exited normally' in log and 'Python Exception' not in log,'natural hook execution')
            c=Counter(tuple(l.split()[1:]) for l in log.splitlines() if l.startswith('NATURAL '))
            natural=[dict(form=list(k[:-1]),ticks=int(k[-1]),count=n) for k,n in sorted(c.items())]
            got={k:int(v) for k,v in re.findall(r'^CASE (\w+) (-?\d+)$',(d/'synthetic.log').read_text(),re.M)}
            require(natural==r['natural'],'natural hook delta')
            require(got==r['synthetic'],'synthetic hook delta')
            same=sha(d/'natural-v116.s')==refs[name]['assembly_sha256']
            require(sha(s/'natural-v116.s')==refs[name]['assembly_sha256'],'old assembly')
            if not same:
                require(name in ('166-166-O0-71','166-166-O0-72'),'unexpected hook delta')
                flags=['-march='+r['arch'],'-mtune='+r['tune'],'-'+r['opt'],'-mlong-long-%dbit'%r['bits']]
                with (d/'control.log').open('xb') as f:
                    subprocess.run([oldcc,'-quiet',*flags,'natural-v116.c','-o','control-v287.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
                require(sha(d/'control-v287.s')==sha(d/'natural-v116.s'),'v287 control')
                old,new=(p.read_text().splitlines() for p in (s/'natural-v116.s',d/'natural-v116.s'))
                require(len(old)==len(new),'assembly extent')
                changes=[(x,y) for x,y in zip(old,new) if x!=y]
                require(len(changes)==3 and all(x.startswith('\tmovem 4,') and y==x.replace('movem','hrrm',1) for x,y in changes),'unexpected store delta')
            with (d/'assemble.log').open('xb') as log:
                subprocess.run([a.prefix/'bin/das','-c','-o',d/'natural-v116.dobj',d/'natural-v116.s'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            if same:require(sha(d/'natural-v116.dobj')==refs[name]['object_sha256'],'hook object')
            fs=[]
            for tag,src in (('old',s/'natural-v116.s'),('new',d/'natural-v116.s')):
                obj=d/(tag+'.dobj');log=d/(tag+'.trace')
                with log.open('xb') as f:
                    subprocess.run([trace,'-c','-o',obj,src],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
                require(sha(obj)==(refs[name]['object_sha256'] if tag=='old' else sha(d/'natural-v116.dobj')),'trace object')
                o=O['object_data'](O['words'](obj));ks,_=T['trace'](log,o['text']+o['data'])
                require('I' not in ks[len(o['text']):],'trace DATA')
                rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
                fs.append(Counter(F['V']['classify'](word,i in rels,False) for i,(word,k) in enumerate(zip(o['text'],ks)) if k=='I'))
            require(fs[0]==Counter({tuple(f):n for f,n in refs[name]['forms']}),'old forms')
            changes=fs[1].copy();changes.subtract(fs[0])
            require(sum(changes.values())==0,'instruction count')
            out.update(assembly_identical=same,form_delta=F['pairs']({k:v for k,v in changes.items() if v}),
                       old_trace_sha256=sha(d/'old.trace'),new_trace_sha256=sha(d/'new.trace'))
            out.update(status='PASS',natural=natural,synthetic=got,
                       assembly_sha256=sha(d/'natural-v116.s'),object_sha256=sha(d/'natural-v116.dobj'),
                       logs={n:sha(d/n) for n in ('trace.log','synthetic.log','assemble.log')},
                       inputs={n:sha(d/n) for n in ('natural-v116.c','trace-v116.gdb','synthetic-v116.c','synthetic-v116.gdb')})
        except Exception as e:out['error']=str(e)
        print(name,out['status'],out.get('error',''),flush=True)
        return out
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(task,rows))
    require(sha(cc)==parent['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-floating-hooks-v308',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=out,
                counts=dict(Counter(r['status'] for r in out)),
                natural_calls=sum(x['count'] for r in out for x in r.get('natural',[])),
                synthetic_checks=sum(len(r.get('synthetic',{})) for r in out),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',report['counts'],report['natural_calls'],report['synthetic_checks'])
    require(report['counts']=={'PASS':14},'incomplete hooks')


if __name__=='__main__':main()
