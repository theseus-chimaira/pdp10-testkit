#!/usr/bin/env python3
"""Compare installed GCC and the staged repair on all 924 natural cells.

Use each real driver, its selected libgcc and the installed assembler,
linker, libc and PDP-6 execution models. Independently reconstruct every
successfully linked image. Retain the exact source, image and model logs.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
O,C,guest=V['O'],V['C'],V['guest']
ANCHOR='100e9babaae6ace556157cfac64998ed27eaff30279ac4ef5f8d1209a5a24507'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def run(cmd,log,d,env):
    with log.open('xb') as f:
        p=subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=f,
                         stderr=subprocess.STDOUT,timeout=180)
    require(p.returncode==0,'command failed: '+str(log))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('installed','candidate','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=8)
    a=ap.parse_args();a.work.mkdir()
    prior=Path((ROOT/'workdir/phase-g-coverage-v305-path.txt').read_text().strip())
    r=prior/'rebind-v305.json';require(sha(r)==ANCHOR,'natural parent')
    h={x['cell']:x for x in json.load(open(ROOT/'manifests/PDP6-GCC-NATURAL-REBIND-20261206-V226.json'))['rows']}
    rows=json.load(open(r))['rows'];require(len(rows)==len(h)==924,'domain')
    profiles={}
    for tag,p in (('installed',a.installed),('candidate',a.candidate)):
        d=a.work/tag;d.mkdir()
        bin=p/'bin';driver=bin/'pdp10-dec-none-gcc'
        env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
        for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
        def output(args):
            return subprocess.check_output([driver,*args],env=env,cwd=d,text=True,timeout=30).strip()
        require(Path(output(['-print-prog-name=cc1'])).resolve()==(p/LIB/'cc1').resolve(),'actual compiler selection '+tag)
        archives={};selection={}
        for arch in ('base','pdp6'):
            for bits in (71,72):
                raw='raw72/' if bits==72 else ''
                key=Path(output(['-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'])).resolve()
                require(key.is_file() and key.is_relative_to(p.resolve()),'libgcc selection')
                paths=(p/LIB/(raw+'freestanding/libp10c-v2.a'),key)
                selection[arch,bits]=paths
                for path in paths:
                    if path not in archives:archives[path]=O['archive'](path)
        paths=[driver,p/LIB/'cc1',p/LIB/'specs',p/LIB/'collect2',p/LIB/'include/float.h',*archives,*[bin/n for n in ('das','dlink','pdp6','pdp6-aap-batch-v1','dxrconvert')]]
        identities={str(f):sha(f) for f in paths}
        for name,src in (('crt','crt0-upstream-v1.s'),('abort','abort-v1.s')):
            run([bin/'das','-F','-C','-O',d/(name+'.dobj'),ROOT/'support'/src],d/(name+'.log'),d,env)
        profiles[tag]=dict(prefix=p,dir=d,bin=bin,env=env,driver=driver,selection=selection,archives=archives,identities=identities)
    def task(row):
        name=row['cell'];src=prior/'rebind-v305'/name/'oracle.c'
        require(sha(src)==row['source_sha256'],'source '+name)
        old=h[name];arch,bits,opt=old['arch'],old['bits'],old['opt']
        result=dict(cell=name,arch=arch,bits=bits,opt=opt,source_sha256=sha(src))
        for tag,p in profiles.items():
            d=p['dir']/name;d.mkdir()
            r=dict(status='FAIL',phase='compile')
            try:
                local=d/'oracle.c';local.write_bytes(src.read_bytes())
                cmd=[p['driver'],'-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
                     '-std=c99','-fno-builtin','-fno-common','-ffreestanding',
                     '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s']
                run(cmd,d/'compile.log',d,p['env'])
                r.update(assembly_sha256=sha(d/'oracle.s'),phase='assemble')
                run([p['bin']/'das','-B','-F','-C','-o','oracle.dobj','oracle.s'],d/'assemble.log',d,p['env'])
                obj=d/'oracle.dobj';o=O['object_data'](O['words'](obj))
                r.update(object_sha256=sha(obj),root_words=[len(o['text']),len(o['data']),o['bss']],phase='link')
                paths=p['selection'][arch,bits];arcs={str(x.relative_to(p['prefix']/LIB)):p['archives'][x] for x in paths}
                roots=[p['dir']/'crt.dobj',obj,p['dir']/'abort.dobj']
                run([p['bin']/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*paths],d/'link.log',d,p['env'])
                addr,link=C['replay'](roots,arcs,d,(),False)
                objects,_,defs=O['resolve']([O['object_data'](O['words'](f)) for f in roots],arcs)
                tw,dw,bw,_,_=O['replay_image'](objects,defs,0o1000)
                r.update(**link,image_words=[tw,dw,bw],phase='execute')
                logs=guest(p['bin'],d,addr,p['env'],tuple(old['expected']),False)
                r.update(**logs,status='PASS',steps=int((d/'aap.log').read_text().splitlines()[0].split()[-1]))
            except Exception as e:r['error']=str(e)
            (d/'result.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
            result[tag]=r
        return result
    results=[]
    with (a.work/'progress-v323.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,rows),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%24==0 or r['candidate']['status']!='PASS':
                print(i,r['cell'],r['installed']['status'],r['candidate']['status'],r['candidate'].get('error',''),flush=True)
    for p in profiles.values():
        for f,digest in p['identities'].items():require(sha(f)==digest,'input drift '+f)
    counts=Counter((r['installed']['status'],r['candidate']['status']) for r in results)
    both=[r for r in results if r['installed']['status']==r['candidate']['status']=='PASS']
    metrics={}
    for tag in profiles:
        metrics[tag]=dict(root_words=[sum(r[tag]['root_words'][j] for r in both) for j in range(3)],
                          image_words=[sum(r[tag]['image_words'][j] for r in both) for j in range(3)],
                          steps=sum(r[tag]['steps'] for r in both))
    report=dict(schema='gcc-pdp6-installed-comparison-v323',parent_sha256=ANCHOR,
                script_sha256=sha(__file__),identities={tag:p['identities'] for tag,p in profiles.items()},
                selections={tag:{'%s-%d'%key:[str(x) for x in paths] for key,paths in p['selection'].items()} for tag,p in profiles.items()},
                rows=results,counts={'/'.join(k):v for k,v in counts.items()},comparable_cells=len(both),metrics=metrics,
                candidate_all_pass=all(r['candidate']['status']=='PASS' for r in results),
                lost_passes=counts['PASS','FAIL'],gained_passes=counts['FAIL','PASS'],
                image_grew_cells=sum(sum(r['candidate']['image_words'])>sum(r['installed']['image_words']) for r in both),
                steps_grew_cells=sum(r['candidate']['steps']>r['installed']['steps'] for r in both))
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',report['counts'],metrics,flush=True)


if __name__=='__main__':main()
