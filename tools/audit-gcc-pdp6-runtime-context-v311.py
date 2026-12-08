#!/usr/bin/env python3
"""Rebind remaining historical G4 images and G3 object contexts.

Retain exact historical caller objects for G4: this is a runtime
dependency audit, not a rebuild with unavailable historical headers.
Recompile all G3 callers using their original testkit headers.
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

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')
ANCHOR='b1338a053eed94f756fb000e74f896ef9fa0846e965a216bfd684259742fa78e'
DOMAINS=(
 ('compat','COMPAT-20261205-V169','ebac747a0fb9e8622c2e5909fc54c4ef27b6f83eabcc14390d9a89292c78a980','gcc-task-g4-compat-v169.vwf6PNtf/check-v169',88),
 ('remaining','REMAINING-REPLAY-20261205-V169','e70bb1bfb6d4a85831e3edf721105e96babc4d11c66369d23a7a293bc811213f','gcc-task-g4-remaining-v169.ycwbjYJp/check-v169',80),
 ('core','CORE-20261205-V170A','a59614196234308a1e0698e6cc9565c0888f7e3b9f4bc9eb8cdf0ea19f0f7cad','gcc-task-g4-core-v170.bkryrf6v/check-v170a',74),
 ('optional','OPTIONAL-20261205-V171A','280af60be2ffe810e8c3b6ed743094a5174c0c7828edb3351388a4d1479aa099','gcc-task-g4-optional-v171.aEGLRAAl/check-v171a',102),
 ('console','CONSOLE-LINK-20261205-V171A','bf6299092016aecabfb9318b7623ec8929256bcbf47152276662aabfe2a69268','gcc-task-g4-optional-v171.aEGLRAAl/console-v171a',2),
)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def load(p):
    return json.loads(Path(p).read_text())


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','previous-prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=6)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-RUNTIME-EXECUTION-RETURN-20261208-V310.json'
    require(sha(p)==ANCHOR,'parent');parent=load(p)
    p=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
    require(sha(p)=='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055','repair');repair=load(p)
    p=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(p)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','baseline');baseline=load(p)
    cc=a.prefix/LIB/'cc1';bin=a.prefix/'bin'
    current=dict(baseline['archive_sha256'])
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        require(current[key]==repair['archive_replacement'][arch]['old_sha256'],'old archive')
        current[key]=repair['archive_replacement'][arch]['new_sha256']
    def bind():
        require(sha(cc)==parent['cc1_sha256'],'compiler')
        for k,h in current.items():require(sha(a.prefix/LIB/k)==h,'current archive '+k)
        for k,h in baseline['archive_sha256'].items():require(sha(a.previous_prefix/LIB/k)==h,'old archive '+k)
        for k,h in baseline['tools_sha256'].items():
            if k!='kcc':require(sha(bin/k)==h,'tool '+k)
    bind()
    C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
    O,L=C['O'],C['L']
    R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v169.py'))
    core=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-core-v170a.py'))
    optional=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-optional-v171a.py'))
    G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
    oldarcs={k:O['archive'](a.previous_prefix/LIB/k) for k in current}
    arcs={k:O['archive'](a.prefix/LIB/k) for k in current}
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    jobs=[]
    for group,n,h,path,count in DOMAINS:
        p=M/('PDP6-GCC-RUNTIME-'+n+'.json')
        require(sha(p)==h,'history '+n);r=load(p)
        folder=Path.home()/'tmp'/path
        require(len(r['rows'])==count,'domain '+group)
        if group=='console':
            require([sha(folder/(x+'.dobj')) for x in ('crt','abort','syscall')]==r['root_sha256'],'console roots')
        else:
            require(sha(folder/'crt.dobj')==r['crt_sha256'],'startup '+group)
            if group in ('core','optional'):require((folder/'abort.dobj').is_file(),'abort root')
        jobs.extend((group,folder,q) for q in r['rows'])
    require(len(jobs)==346,'domain')
    def task(job):
        group,folder,r=job
        arch=r['arch'];b=r.get('bits',71);tag=r.get('tag','console')
        raw='raw72/' if b==72 else ''
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        libc=raw+'freestanding/libp10c-v2.a'
        name=arch if group=='console' else ('%d-%s-%s-%s'%(b,arch,r['opt'],tag) if 'opt' in r else '%d-%s-%s'%(b,arch,tag))
        d=a.work/group/name;d.mkdir(parents=True)
        s=folder/name;out=dict(group=group,cell=name,status='FAIL')
        try:
            terminal=r.get('terminal',False)
            names=r.get('names',[x['symbol'] for x in r.get('entries',[])])
            if group=='console':
                keys=['freestanding/libp10stdio-daimos-v1.a','freestanding/libp10stdio-v2.a',libc,key]
                roots=[folder/(n+'.dobj') for n in ('crt','abort','syscall')]+[s/'client.dobj']
                names=('printf','puts','putchar','vprintf','__p10stdio_vformat_v2')
                require(sha(s/'negative.log')==r['negative_sha256'] and not (s/'missing.dxr').exists(),'missing veneer')
            else:
                roots=[folder/'crt.dobj',s/'oracle.dobj']
                keys=[key] if group=='remaining' else [libc,key]
                if group in ('core','optional'):
                    roots.append(folder/'abort.dobj')
                    names=[x['name'] for x in r['tested']]
                    target=r['tested'][0]['archive']
                    keys=list(dict.fromkeys([target]+(['freestanding/libp10stdio-v2.a'] if group=='optional' and tag=='console' else [])+[libc,key]))
                sources=[p for p in (s/'oracle.s',s/'oracle.c') if p.is_file()]
                require(any(sha(p)==r['input_sha256'] for p in sources),'historical input')
            require(sha(s/('client.dobj' if group=='console' else 'oracle.dobj'))==r['object_sha256'],'root object')
            require(sha(s/'guest.dxr')==r['image_sha256'] and sha(s/'guest.map')==r['map_sha256'],'historical image')
            oa,ol=C['replay'](roots,{k:oldarcs[k] for k in keys},s,names,terminal)
            require(ol['selected']==r['selected'],'old provider')
            if group=='remaining':
                ver='v169' if terminal else 'v103'
                for n,k in (('aap','aap_sha256'),('simh','simh_sha256')):
                    require(sha(s/(n+'-'+ver+'.log'))==r[k],'old log')
            elif group!='console':
                require(C['verify_logs'](s,oa,int(terminal))=={k:r[k] for k in ('aap_log_sha256','simh_log_sha256')},'old model')
            oldroot=[O['object_data'](O['words'](p)) for p in roots]
            before,_,_=O['resolve'](oldroot,{k:oldarcs[k] for k in keys})
            after,sel,_=O['resolve'](oldroot,{k:arcs[k] for k in keys})
            out.update(old_selected=ol['selected'],new_selected=[list(x) for x in sel],selected_bodies_identical=before==after,root_sha256=[sha(p) for p in roots])
            if before==after:
                _,link=C['replay'](roots,{k:arcs[k] for k in keys},s,names,terminal)
                out.update(status='LINK_IDENTITY' if group=='console' else 'RETAINED_IDENTITY',**link)
            else:
                require(group in ('compat','remaining') and terminal and b==71 and '__mulvdi3' in names,'unexpected changed selection')
                L['run']([bin/'dlink','--integer-abi='+str(b),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[a.prefix/LIB/k for k in keys]],d/'link.log',env)
                addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,names,True)
                if group=='remaining':
                    R['execute_terminal'](bin,d,d/'guest.dxr',addr,env)
                    logs={n+'_log_sha256':sha(d/(n+'-v169.log')) for n in ('aap','simh')}
                else:logs=C['execute'](bin,d,d/'guest.dxr',addr,env,True)
                out.update(status='FRESH_PASS',**link,**logs)
        except Exception as e:out['error']=str(e)
        (d/'result.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
        return out
    rows=[]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,jobs),1):
            rows.append(r)
            if i%48==0 or r['status']!='RETAINED_IDENTITY':print(i,r['group'],r['cell'],r['status'],r.get('error',''),flush=True)
    counts=Counter(r['status'] for r in rows)
    # G3 recompile using the original fixture options and testkit headers.
    p=M/'PDP6-GCC-RUNTIME-RECHECK-20261207-V261.json'
    require(sha(p)=='361af114fb580968e6ef568da5e0b4a11ca3cc0bd9d19f5bbab8d6bc1e7fa70c','G3 manifest')
    g3=load(p)
    I=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-relocation-inventory-v163.py'))
    ref=load(M/'PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json')
    require(sha(M/'PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json')==
            '188f6308543404aa7ca28caecc031b2d06864da212f2453b15c7726c04002a7b','G3 base')
    folder=Path.home()/'tmp/gcc-rebind-v261.pjln2ird/runtime-v261/g3'
    def g3task(r):
        x=r['configuration'];b,arch,opt=x['bits'],x['arch'],x['opt']
        name='%s-%s-%d-%s'%(Path(x['fixture']).stem,arch,b,opt)
        d=a.work/'g3'/name;d.mkdir(parents=True)
        src=ROOT/'tests/semantic/regression'/x['fixture'];old=folder/name/'candidate.dobj';obj=d/'candidate.dobj'
        out=dict(cell=name,status='FAIL')
        try:
            require(sha(old)==r['object_sha256'],'prior G3 object')
            cmd=['-march='+arch,'-mlong-long-%dbit'%b,'-'+opt,*['-I'+str(ROOT/'support'/n) for n in ('gcc','common','include')],'-c',src,'-o']
            L['run']([bin/'pdp10-dec-none-gcc',*cmd,obj],d/'compile.log',env)
            data=I['summarize'](O['words'](obj))
            require(data['abi']==b and data['imports']==r['object']['imports'],'G3 ABI/imports')
            require({(e['name'],e['section']) for e in data['exports']}==
                    {(e['name'],e['section']) for e in r['object']['exports']},'G3 exports')
            require(set(data['forms'])<=set(ref['summaries']['gcc']['forms']),'new G3 relocation form')
            same=sha(obj)==sha(old)
            if not same:
                prior=d/'v287.dobj'
                L['run']([a.previous_prefix/'bin/pdp10-dec-none-gcc',*cmd,prior],d/'v287.log',
                         dict(env,PDP10_PREFIX=str(a.previous_prefix)))
                require(sha(prior)==sha(obj),'new v301 G3 delta')
            raw='raw72/' if b==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
            roots=[O['object_data'](O['words'](p)) for p in (folder/'crt.dobj',obj,folder/'abort.dobj')]
            before,_,_=O['resolve'](roots,{k:oldarcs[k] for k in keys})
            after,sel,_=O['resolve'](roots,{k:arcs[k] for k in keys})
            require(before==after,'G3 archive delta')
            out.update(status='OBJECT_IDENTITY',object_sha256=sha(obj),source_sha256=sha(src),selected=[list(x) for x in sel],object=data)
            if not same:
                files=[folder/'crt.dobj',obj,folder/'abort.dobj']
                L['run']([bin/'dlink','--integer-abi='+str(b),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*files,*[a.prefix/LIB/k for k in keys]],d/'link.log',env)
                addr,link=C['replay'](files,{k:arcs[k] for k in keys},d,(),False)
                logs=G['guest'](bin,d,addr,env,(0,0),False)
                out.update(status='FRESH_PASS',v287_object_sha256=sha(prior),**link,**logs)
        except Exception as e:out['error']=str(e)
        return out
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:grows=list(pool.map(g3task,g3['gcc_objects']))
    gc=Counter(r['status'] for r in grows)
    bind()
    result=dict(g3_fresh_model_runs=2*gc['FRESH_PASS'],schema='gcc-pdp6-runtime-context-v311',parent_sha256=ANCHOR,cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,counts=dict(counts),g3_rows=grows,g3_counts=dict(gc),
                fresh_model_runs=2*counts['FRESH_PASS'],retained_model_runs=2*counts['RETAINED_IDENTITY'],
                g4_caller_recompile_complete=False,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(counts),dict(gc),flush=True)
    require(counts=={'RETAINED_IDENTITY':334,'FRESH_PASS':10,'LINK_IDENTITY':2} and gc=={'OBJECT_IDENTITY':48,'FRESH_PASS':24},'incomplete rebind')


if __name__=='__main__':main()
