#!/usr/bin/env python3
"""Check exact request sequences for partial-width dynamic fields."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-SCALAR-FINAL-20261206-V202A.json'
WATCH=M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json'
FIXTURE='gcc-pdp6-packed-wide-transactions-v203.c'
OLD_FIXTURE='gcc-pdp6-packed-wide-field-v203.c'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-transactions-v202.py'))
C,O,sha,require,L,guest,observer=(V[k] for k in ('C','O','sha','require','L','guest','observer'))


def inspect(path,addr):
    groups=[];current=None
    for line in path.read_text().splitlines():
        if not line.startswith('WATCH202 '):
            continue
        m=re.fullmatch(r'WATCH202 ([0-7]{6}) ([01]) ([01])',line)
        require(m is not None,'malformed watch event')
        a,r,w=int(m[1],8),int(m[2]),int(m[3])
        if a==addr['phase']:
            require(w==1,'marker not a write')
            if current is None:current=[]
            else:groups.append(current);current=None
        elif current is not None:
            current.append((a,r,w))
    require(current is None and len(groups)==16,'marker interval count')
    expected=[]
    for i in range(4):
        for name,pos,stride,width in (('watch_scalar',45,63,45),
                                      ('watch_pair',38,99,70)):
            bit=pos+stride*i
            first=addr[name]+bit//36
            start=bit%36
            end=start+width
            words=(end+35)//36
            writes=[]
            for j in range(words):
                n=min(end,36*(j+1))-max(start,36*j)
                require(0<n<=36,'oracle extent')
                if n!=36:
                    writes.append((first+j,1,0))
                writes.append((first+j,0,1))
            expected.extend([writes,[(first+j,1,0) for j in range(words)]])
    require(groups==expected,'unexpected physical requests: '+str([
        (i,x,y) for i,(x,y) in enumerate(zip(groups,expected)) if x!=y]))
    return groups


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','semantic','semantic-work','old-semantic-work',
              'old-watch-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    semantic=json.loads(a.semantic.read_text())
    require(semantic['parent_sha256']==sha(PARENT),'parent identity')
    require(sha(WATCH)==prior['manifests'][WATCH.name],'old watch identity')
    old_watch=json.loads(WATCH.read_text())
    require(old_watch['cc1_sha256']['candidate']==semantic['cc1_sha256']['old'],
            'old observer compiler identity')
    for n,h in semantic['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for ver,prefix in (('candidate',a.prefix),('old',a.old_prefix)):
        lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
        require(sha(lib/'cc1')==semantic['cc1_sha256'][ver],'cc1 identity')
        for n,h in prior['tools_sha256'].items():
            require(sha(prefix/'bin'/n)==h,'tool drift '+n)
        for n,h in prior['archive_sha256'].items():
            require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    exe,model=observer(a.work)
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):
        require(model[k]==old_watch['observer'][k],'observer model drift '+k)
    env=dict(os.environ,PDP10_PREFIX=str(a.old_prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    rows=[r for r in semantic['rows'] if r['fixture']==FIXTURE]
    require(len(rows)==16,'candidate grid')
    def task(row):
        bits,arch,opt=(row[k] for k in ('bits','arch','opt'))
        d=a.semantic_work/('candidate-%d-%s-%s-%s'%(bits,arch,opt,Path(FIXTURE).stem))
        for file,key in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('oracle.c','input_sha256')):
            require(sha(d/file)==row[key],'candidate artifact '+file)
        addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
        result=a.work/('candidate-%d-%s-%s.log'%(bits,arch,opt))
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],
               WATCH202_M='%o'%addr['phase'])
        L['run']([exe,d/'batch-v196.txt'],result,e)
        text=result.read_text()
        require('P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[n]) in text
                for i,n in enumerate(('__test_exit','fail_id'))),'observer guest result')
        groups=inspect(result,addr)
        return dict(bits=bits,arch=arch,opt=opt,image_sha256=row['image_sha256'],
                    log_sha256=sha(result),groups=groups)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(task,rows))
    # Retain the previous scalar/DI pulse traces only for identical images.
    kept=[]
    prior_rows={(r['bits'],r['arch'],r['opt']):r for r in old_watch['rows']}
    for row in semantic['rows']:
        if row['fixture']!='gcc-pdp6-packed-transactions-v202.c':
            continue
        bits,arch,opt=(row[k] for k in ('bits','arch','opt'))
        previous=prior_rows[bits,arch,opt]
        d=a.old_semantic_work/('candidate-%d-%s-%s-gcc-pdp6-packed-transactions-v202'%(bits,arch,opt))
        path=a.old_watch_work/('candidate-%d-%s-%s.log'%(bits,arch,opt))
        require(row['evidence']=='retained-identical-assembly'
                and row['image_sha256']==previous['image_sha256']==sha(d/'guest.dxr'),
                'changed previous transaction image')
        require(sha(path)==previous['log_sha256'],'old transaction trace drift')
        require(sha(d/'guest.map')==row['map_sha256'],'old map drift')
        addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
        groups=V['inspect'](path,addr,False)
        require([[list(x) for x in group] for group in groups]==previous['groups'],'old group drift')
        kept.append(dict(bits=bits,arch=arch,opt=opt,image_sha256=row['image_sha256'],
                         log_sha256=sha(path)))
    require(len(kept)==16,'previous transaction grid')
    # Natural negative controls on both integer ABIs, optimized profile.
    controls=[]
    for bits in (71,72):
        old=a.work/('old-%d-pdp6-O2'%bits);old.mkdir()
        bin=a.old_prefix/'bin';lib=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
        f=ROOT/'tests/semantic/regression'/OLD_FIXTURE
        (old/'oracle.c').write_bytes(f.read_bytes())
        cmd=[bin/'pdp10-dec-none-gcc','-march=pdp6','-mlong-long-%dbit'%bits,'-O2',
             '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
             old/'oracle.c','-o',old/'oracle.s']
        L['run'](cmd,old/'compile.log',env)
        L['run']([bin/'das','-F','-C','-O',old/'oracle.dobj',old/'oracle.s'],old/'assemble.log',env)
        objs=[a.semantic_work/'crt.dobj',old/'oracle.dobj',a.semantic_work/'abort.dobj']
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a','pdp6/'+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',old/'guest.dxr',
                  '-M',old/'guest.map',*objs,*[lib/n for n in keys]],old/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},old,(),False)
        logs=guest(bin,old,addr,env,(1,3),False)
        controls.append(dict(bits=bits,expected=[1,3],input_sha256=sha(f),
                             assembly_sha256=sha(old/'oracle.s'),object_sha256=sha(old/'oracle.dobj'),
                             **link,**logs))
    for n,h in model['input_sha256'].items():
        require(sha(ROOT.parent/n)==h,'observer input drift '+n)
    report=dict(schema='gcc-pdp6-packed-wide-transactions-v203',
                parent_sha256=sha(PARENT),semantic_sha256=sha(a.semantic),
                script_sha256=sha(Path(__file__)),cc1_sha256=semantic['cc1_sha256'],
                observer=model,rows=results,old_controls=controls,
                candidate_intervals=16*len(results),retained_intervals=16*len(kept),
                retained_traces=kept,prior_watch_sha256=sha(WATCH),
                physical_hardware_claim=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 new traces / 256 intervals, 256 retained intervals; four old failures')


if __name__=='__main__':
    main()
