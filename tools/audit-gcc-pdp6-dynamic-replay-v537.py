#!/usr/bin/env python3
"""Replay 28 bounded dynamic roots and retain exact no-library guest images.

No new context qualification is inferred from printer identity. Replay
all independent profiles and preserve failures before joining evidence.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
OLD = '20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75'
NEW = '5d87b5750f9d5bbb2a8d95ba7e2a3c6d22b506480d608615a8318c7239d8ca7f'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def markers(p):
    return [l for l in p.read_text().splitlines()
            if l.startswith(('CASE ', 'REJECT ', 'DONE '))]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'work', 'output'):
        ap.add_argument('--'+n, type=Path, required=True)
    a = ap.parse_args()
    a.work.mkdir()
    cc = a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==NEW, 'compiler')
    mf=M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json'
    require(sha(mf)=='b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042','system anchor')
    system=load(mf)
    dep=M/'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json'
    require(sha(dep)=='0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493','current anchor')
    system['files']=load(dep)['installed_files']
    def bind():
        for k,h in system['files'].items():require(sha(a.prefix/k)==h,'installed '+k)
        for k,h in system['tool_sha256'].items():
            if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
    bind()
    parents = {}
    for version, name, digest in (
        (297, 'DYNAMIC-REBIND', '7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994'),
        (298, 'DYNAMIC-LENGTH-STACK', '647322e0c0c8192952b840775f9d9485c1f9d899158836903384f99ee38385ac'),
    ):
        p = M/('PDP6-GCC-%s-20261207-V%d.json'%(name,version))
        require(sha(p)==digest, 'parent')
        parents[version] = load(p)
    def report(version,name):
        m = parents[version]
        p = Path(m['private_work'])/name
        require(sha(p)==m['reports'][name], 'report '+name)
        r = load(p)
        require(r['cc1_sha256']==OLD, 'prior compiler')
        return p, r
    jobs = []
    for name in ('loadhi-length-v274-v297','loadhi-native-address-v274-v297',
                 'signed-storehi-length-v275-v297','native-reg-length-v276-v297',
                 'byte-memory-length-v277-v297'):
        p,r=report(297,name+'.json')
        require(not r['errors'] and not r['deviations'], 'prior status')
        for q in r['profiles']:
            jobs.append((name,q,p.with_suffix('')/q['profile'],len(q['results']),len(q['rejected'])))
    p,r=report(298,'replay-v298.json')
    for q in r['profiles']:
        require(q['status']=='PASS', 'prior length status')
        jobs.append((q['family'],q,p.with_suffix('')/q['family']/q['profile'],q['cases'],q['rejected']))
    p,r=report(298,'stack-r2-v298.json')
    for q in r['profiles']:
        require(q['status']=='PASS','prior stack status')
        jobs.append(('stack',q,p.with_suffix('')/q['profile'],q['cases'],0))
    require(len(jobs)==48,'profile extent')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)

    def task(job):
        family,q,s,count,reject=job
        d=a.work/family/q['profile'];d.mkdir(parents=True)
        out=dict(family=family,profile=q['profile'],status='FAIL')
        try:
            require(sha(s/'probe.gdb')==q['script_sha256'] and
                    sha(s/'gdb.log')==q['log_sha256'],'prior probe identity')
            if 'seed_sha256' in q:
                require(sha(s/'seed.s')==q['seed_sha256'],'prior seed')
            old=markers(s/'gdb.log')
            require(sum(l.startswith('CASE ') for l in old)==count and
                    sum(l.startswith('REJECT ') for l in old)==reject,'prior extent')
            for n in ('probe.gdb','seed.c'):
                shutil.copyfile(s/n,d/n)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],
                               cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,
                               check=True,timeout=240)
            log=(d/'gdb.log').read_text()
            require('exited normally' in log and 'Python Exception' not in log and
                    'Traceback' not in log,'probe completion')
            require(markers(d/'gdb.log')==old,'recognition/length/elision delta')
            require(sha(d/'seed.s')==sha(s/'seed.s'),'seed delta')
            hashes={p.name:sha(p) for p in s.glob('seq-*.s')}
            require(hashes=={p.name:sha(p) for p in d.glob('seq-*.s')},'sequence delta')
            if family!='extension':
                require(len(hashes)==count,'sequence extent')
            if 'results' in q:
                require(all(hashes['seq-%03d.s'%x['index']]==x['sequence_sha256']
                            for x in q['results']),'prior sequence hashes')
            if 'sequence_hashes' in q:
                require([hashes[k] for k in sorted(hashes)]==q['sequence_hashes'],'stack hashes')
            out.update(status='PASS',cases=count,rejected=reject,sequence_sha256=hashes,
                       script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),
                       log_sha256=sha(d/'gdb.log'))
        except Exception as e:
            out['error']=str(e)
        return out
    rows=[]
    with (a.work/'progress-v500.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            print(r['family'],r['profile'],r['status'],r.get('error',''),flush=True)
    # Exact emitted instructions permit retention only for independent
    # guest images with no archive dependencies, all artifacts checked.
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
    C=V['C']
    guests=[]
    for version,name in ((297,'signed-storehi-exec-v297-run-v297.json'),
                         (297,'native-reg-exec-v276-run-v297.json'),
                         (297,'byte-memory-exec-v277-run-v297.json'),
                         (298,'stack-r2-v298.json')):
        p,r=report(version,name)
        for q in r.get('guests',r.get('rows')):
            d=p.with_suffix('')/q['cell']
            g=dict(report=name,cell=q['cell'],status='FAIL')
            try:
                require(not q['selected'],'unexpected runtime dependency')
                for file,key in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),
                                 ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),
                                 ('simh.log','simh_log_sha256')):
                    require(sha(d/file)==q[key],'guest artifact '+file)
                objs=[d/('%d.dobj'%i) for i in range(len(q['objects']))]
                require([sha(p) for p in objs]==q['objects'],'guest objects')
                _,link=C['replay'](objs,{},d,(),False)
                require(link['image_sha256']==q['image_sha256'] and
                        link['map_sha256']==q['map_sha256'],'guest replay')
                g.update(status='RETAINED_IDENTITY',checks=q['checks'],
                         negative=q['negative'],image_sha256=link['image_sha256'])
            except Exception as e:g['error']=str(e)
            guests.append(g)
    bind();require(sha(cc)==NEW,'compiler drift')
    counts=Counter(r['status'] for r in rows);gc=Counter(g['status'] for g in guests)
    result=dict(schema='gcc-pdp6-dynamic-replay-v537',cc1_sha256=NEW,
                script_sha256=sha(__file__),rows=rows,counts=dict(counts),
                cases=sum(r.get('cases',0) for r in rows),
                rejects=sum(r.get('rejected',0) for r in rows),
                guests=guests,guest_counts=dict(gc),
                retained_model_runs=2*gc['RETAINED_IDENTITY'],
                fresh_model_runs=0,source_complete=False,deployment_ready=False,
                cost_rebind_complete=False)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),result['cases'],result['rejects'],dict(gc),flush=True)
    require(counts=={'PASS':48} and result['cases']==5104 and result['rejects']==80 and
            gc=={'RETAINED_IDENTITY':68},'incomplete rebind')


if __name__=='__main__':
    main()
