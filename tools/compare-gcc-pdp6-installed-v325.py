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
import re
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
    ap.add_argument('--prior',type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    prior=Path((ROOT/'workdir/phase-g-coverage-v305-path.txt').read_text().strip())
    r=prior/'rebind-v305.json';require(sha(r)==ANCHOR,'natural parent')
    h={x['cell']:x for x in json.load(open(ROOT/'manifests/PDP6-GCC-NATURAL-REBIND-20261206-V226.json'))['rows']}
    rows=json.load(open(r))['rows'];require(len(rows)==len(h)==924,'domain')
    m=ROOT/'manifests'
    base=json.load(open(m/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'))
    bw=Path(base['private_work']);require(sha(bw/'guest-v288.json')==base['reports']['guest-v288.json'],'v288 guest parent')
    oldguests={r['cell']:r for r in json.load(open(bw/'guest-v288.json'))['rows']}
    hist=json.load(open(m/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'))
    delta=m/'PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(delta)==hist['manifest_sha256'][delta.name],'v260 parent')
    changes={r['cell'] for r in json.load(open(delta))['rows']}
    interrupted=a.work.parent/'compare-v323'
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
        for n in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):
            require(sha(bin/n)==hist['tools_sha256'][n],'historical model identity '+n)
        for name,src in (('crt','crt0-upstream-v1.s'),('abort','abort-v1.s')):
            run([bin/'das','-F','-C','-O',d/(name+'.dobj'),ROOT/'support'/src],d/(name+'.log'),d,env)
        profiles[tag]=dict(prefix=p,dir=d,bin=bin,env=env,driver=driver,selection=selection,archives=archives,identities=identities)
    def model_result(p,d,addr,limit):
        req=d/'batch-v324.txt'
        req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n%d\n%s\n'%(d/'guest.dxr',limit,'\n'.join('%o'%addr[s] for s in ('__test_exit','fail_id'))))
        with (d/'aap.log').open('xb') as f:
            aap=subprocess.run([p['bin']/'pdp6-aap-batch-v1',req],cwd=d,env=p['env'],stdout=f,stderr=subprocess.STDOUT,timeout=180)
        image=d/'guest.simh';script=d/'guest.ini'
        run([p['bin']/'dxrconvert','--simh','-b','1000','--no-go',d/'guest.dxr',image],d/'convert.log',d,p['env'])
        script.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep %d\n'%(image,limit)+
                          ''.join('echo CHECK %s\nexamine %o\n'%(k,addr[k]) for k in ('__test_exit','fail_id'))+'quit\n')
        run([p['bin']/'pdp6',script],d/'simh.log',d,p['env'])
        return classify(d,addr,limit)

    def classify(d,addr,limit):
        al=(d/'aap.log').read_text();sl=(d/'simh.log').read_text()
        result=dict(aap_log_sha256=sha(d/'aap.log'),simh_log_sha256=sha(d/'simh.log'),budget=limit)
        head=al.splitlines()[0] if al.splitlines() else ''
        match=re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} ([1-9][0-9]*)',head)
        if not match or 'HALT instruction, PC: 000000' not in sl:
            result.update(status='BUDGET_OR_STOP',aap_stop=head)
            return result
        actual=[]
        for i,k in enumerate(('__test_exit','fail_id')):
            a=re.search(r'^P10RUN_WORD_V1 %d %06o ([0-7]{12})$'%(i,addr[k]),al,re.M)
            b=re.search(r'^CHECK '+k+r'\s*\n0*%o:\s+([0-7]{12})\s*$'%addr[k],sl,re.M)
            require(a and b and a.group(1)==b.group(1),'model disagreement')
            actual.append(int(a.group(1),8))
        result.update(status='PASS' if actual==[0,0] else 'WRONG_RESULT',actual=actual,steps=int(match.group(1)))
        return result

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
                tw,dw,bss,_,_=O['replay_image'](objects,defs,0o1000)
                r.update(**link,image_words=[tw,dw,bss],phase='execute')
                # A complete identical image and map imply identical
                # behavior on the identical model binaries. Bind the
                # original logs, not merely the old object hash.
                g=oldguests[name]
                art=(bw/'guest-v288'/name if g['status']=='FRESH_PASS' else
                     Path(hist['private_prefix']).parent/'natural-replay-v260'/name if name in changes else
                     Path(old['prior_artifact']))
                if link['image_sha256']==row['image_sha256'] and link['map_sha256']==row['map_sha256']:
                    for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                        require(sha(art/f)==row[k],'retained '+f)
                    logs=guest(p['bin'],art,addr,p['env'],tuple(old['expected']),True)
                    r.update(**logs,status='PASS',steps=row['new_steps'],evidence='RETAINED_V305_IMAGE',artifact=str(art))
                else:
                    earlier=interrupted/tag/name
                    if (earlier/'result.json').is_file() and all((earlier/f).is_file() for f in ('guest.dxr','guest.map','aap.log','simh.log')) and sha(earlier/'guest.dxr')==link['image_sha256'] and sha(earlier/'guest.map')==link['map_sha256']:
                        q=classify(earlier,addr,100000000)
                        if q['status'] in ('PASS','WRONG_RESULT'):
                            r.update(q,evidence='RETAINED_V323_IMAGE',artifact=str(earlier))
                    if r['status']=='FAIL':
                        # Use the same generous relative budget for both
                        # candidates. Exceeding it is not a wrong result.
                        limit=min(100000000,max(100000,4*row['new_steps']))
                        r.update(model_result(p,d,addr,limit),evidence='FRESH',artifact=str(d))
            except Exception as e:r['error']=str(e)
            (d/'result.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
            result[tag]=r
        return result
    previous=json.load(a.prior.open())
    require(previous['script_sha256']==sha(ROOT/'tools/compare-gcc-pdp6-installed-v324.py'),'prior script')
    require(previous['identities']=={tag:p['identities'] for tag,p in profiles.items()},'prior input identities')
    oldrows={r['cell']:r for r in previous['rows']}
    require(len(oldrows)==924 and set(oldrows)==set(h),'prior comparison extent')
    # Reuse completed records only after checking their complete images
    # and model logs. Re-run every failed candidate or harness error.
    results=[];pending=[]
    for row in rows:
        priorrow=oldrows[row['cell']]
        if priorrow['candidate']['status']!='PASS' or priorrow['installed']['status']=='FAIL':
            pending.append(row);continue
        for tag,p in profiles.items():
            r=priorrow[tag]
            d=a.prior.with_suffix('')/tag/row['cell']
            require(sha(d/'oracle.c')==row['source_sha256'],'retained source')
            require(sha(d/'oracle.s')==r['assembly_sha256'] and sha(d/'oracle.dobj')==r['object_sha256'],'retained compile')
            require(sha(d/'guest.dxr')==r['image_sha256'] and sha(d/'guest.map')==r['map_sha256'],'retained image')
            art=Path(r['artifact'])
            require(sha(art/'guest.dxr')==r['image_sha256'] and sha(art/'guest.map')==r['map_sha256'],'retained executed image')
            for n in ('aap','simh'):require(sha(art/(n+'.log'))==r[n+'_log_sha256'],'retained model log')
            addr={k:int(v,8) for k,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
            actual=classify(art,addr,r.get('budget',100000000))
            require(actual['status']==r['status'] and (r['status']!='PASS' or actual['steps']==r['steps']),'retained execution')
        results.append(priorrow)
    print('retained',len(results),'retry',len(pending),flush=True)
    with (a.work/'progress-v325.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,pending),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%24==0 or r['candidate']['status']!='PASS':
                print(i,r['cell'],r['installed']['status'],r['candidate']['status'],r['candidate'].get('error',''),flush=True)
    require(len(results)==924 and len({r['cell'] for r in results})==924,'final domain')
    results.sort(key=lambda r:r['cell'])
    for p in profiles.values():
        for f,digest in p['identities'].items():require(sha(f)==digest,'input drift '+f)
    counts=Counter((r['installed']['status'],r['candidate']['status']) for r in results)
    both=[r for r in results if r['installed']['status']==r['candidate']['status']=='PASS']
    metrics={}
    for tag in profiles:
        metrics[tag]=dict(root_words=[sum(r[tag]['root_words'][j] for r in both) for j in range(3)],
                          image_words=[sum(r[tag]['image_words'][j] for r in both) for j in range(3)],
                          steps=sum(r[tag]['steps'] for r in both))
    report=dict(schema='gcc-pdp6-installed-comparison-v325',prior_report_sha256=sha(a.prior),retained_comparison_cells=924-len(pending),retry_cells=len(pending),parent_sha256=ANCHOR,
                script_sha256=sha(__file__),identities={tag:p['identities'] for tag,p in profiles.items()},
                selections={tag:{'%s-%d'%key:[str(x) for x in paths] for key,paths in p['selection'].items()} for tag,p in profiles.items()},
                rows=results,counts={'/'.join(k):v for k,v in counts.items()},comparable_cells=len(both),metrics=metrics,
                candidate_all_pass=all(r['candidate']['status']=='PASS' for r in results),
                lost_passes=sum(v for (x,y),v in counts.items() if x=='PASS' and y!='PASS'),gained_passes=sum(v for (x,y),v in counts.items() if x!='PASS' and y=='PASS'),
                image_grew_cells=sum(sum(r['candidate']['image_words'])>sum(r['installed']['image_words']) for r in both),
                steps_grew_cells=sum(r['candidate']['steps']>r['installed']['steps'] for r in both))
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',report['counts'],metrics,flush=True)


if __name__=='__main__':main()
