#!/usr/bin/env python3
"""Isolate the failed nested additions without losing independent cases."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-addition-v313.py'))
sha,require,harness,C,L,guest=(V[k] for k in ('sha','require','harness','C','L','guest'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/V['T']['LIB'];require(sha(cc)==V['CC'],'compiler')
    prior=json.loads(a.prior.read_text());old=a.prior.with_suffix('')
    require(prior['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-addition-v313.py'),'prior script')
    require(prior['counts']=={'PASS':40,'FAIL':12},'prior scope')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    jobs=[]
    for p in prior['profiles']:
        profile=p['profile'];require(p['status']=='PASS','profile')
        if not profile.startswith('pdp6-'):continue
        groups={}
        for o in p['observations']:
            c=prior['rows'][o['index']]
            if c['code']!=147:continue
            f=old/profile/('seq-%03d.s'%o['index'])
            require(sha(f)==o['sequence_sha256'],'sequence')
            bad='TOOBIG' in f.read_text()
            groups.setdefault((c['a'],c['x'],bad),[]).append((c,f.read_text()))
        for (x,y,bad),g in groups.items():
            jobs.append((profile,x,y,bad,g))
    require(len(jobs)==24,'isolation extent')
    def execute(job):
        profile,x,y,bad,group=job;name='%s-%d-%d-%s'%(profile,x,y,'bad' if bad else 'valid')
        d=a.work/name;d.mkdir()
        r=dict(cell=name,profile=profile,status='FAIL',malformed_literal=bad,rows=[c for c,s in group])
        try:
            src=d/'oracle.s';text,n=harness(group);src.write_text(text)
            r['source_sha256']=sha(src)
            objs=[]
            for j,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%j);log=d/('%d-as.log'%j)
                if bad and j==1:
                    with log.open('xb') as f:
                        p=subprocess.run([a.prefix/'bin/das','-c','-o',obj,s],env=env,stdout=f,stderr=subprocess.STDOUT)
                    require(p.returncode!=0 and 'TOOBIG' in log.read_text(),'isolated assembler failure')
                    r.update(status='TARGET_FAIL',assembler_log_sha256=sha(log),blocked_vectors=n)
                    return r
                L['run']([a.prefix/'bin/das','-c','-o',obj,s],log,env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
            r.update(status='PASS',checks=n,objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        return r
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows=[]
        for r in pool.map(execute,jobs):
            rows.append(r);print(r['cell'],r['status'],r.get('error',''),flush=True)
    # A natural C expression is well-defined modulo 2^36. Establish
    # whether the malformed synthetic RTL is produced by these sources.
    natural=[]
    src=a.work/'natural-v313.c'
    src.write_text('unsigned f(unsigned x){return (x+0400000000000U)+0400000000000U;}\nunsigned g(unsigned x){return (x+0377777777777U)+0377777777777U;}\n')
    for bits in (71,72):
        for opt in ('O0','O2','Os'):
            asm=a.work/('natural-%d-%s.s'%(bits,opt))
            p=subprocess.run([cc,'-quiet','-march=pdp6','-mlong-long-%dbit'%bits,'-'+opt,'-dp',src,'-o',asm],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            obj=asm.with_suffix('.dobj')
            q=subprocess.run([a.prefix/'bin/das','-c','-o',obj,asm],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) if p.returncode==0 else p
            natural.append(dict(bits=bits,opt=opt,compile_rc=p.returncode,assemble_rc=q.returncode,
                                assembly_sha256=sha(asm) if asm.exists() else None,
                                object_sha256=sha(obj) if obj.exists() else None,
                                uses_nested_add='*addsi3_nested_const' in asm.read_text() if asm.exists() else False))
    counts=Counter(r['status'] for r in rows)
    out=dict(schema='gcc-pdp6-addition-isolate-v313',cc1_sha256=sha(cc),script_sha256=sha(__file__),
             prior_sha256=sha(a.prior),counts=dict(counts),rows=rows,natural=natural,natural_source_sha256=sha(src),
             positive_checks=2*sum(r.get('checks',0) for r in rows),blocked_vectors=sum(r.get('blocked_vectors',0) for r in rows),
             fresh_model_runs=2*counts['PASS'],source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(counts),out['positive_checks'],out['blocked_vectors'],flush=True)
    require(counts=={'PASS':12,'TARGET_FAIL':12},'unexpected isolation result')


if __name__=='__main__':main()
