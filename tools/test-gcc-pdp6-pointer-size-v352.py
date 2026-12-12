#!/usr/bin/env python3
"""Compare corrected v322 and private v352 optional runtime candidates.

Recompile all 102 historical optional callers with both compilers.
Rebuild each link with the corresponding corrected heap/stdio archives;
never treat the smaller older installed libraries as the correct size
baseline. Check independent DOBJ/DXR replay and actual dual-model results.
No installed file is modified. Record both positive and negative costs.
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
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-callers-v330.py'))
O,C,L,require=(V[k] for k in ('O','C','L','require'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
LIB=V['LIB']
ANCHORS={
 'PDP6-GCC-PHASE-G-PACKED-REQUESTS-20261208-V351.json':'efc38b4f1c54b0e65f06ce8599051448bf8e32e1176c84f7f728987b5c6da348',
 'PDP6-GCC-PHASE-G-BUILD-20261208-V332.json':'b5a22ca2654e30b120f2d209672e84f1a4de78f4c1a309bd7bf1347e7723ce9d',
 'PDP6-GCC-RUNTIME-OPTIONAL-20261205-V171A.json':'280af60be2ffe810e8c3b6ed743094c0c7828edb3351388a4d1479aa099',
}
# The historical optional manifest digest is fixed independently of the
# candidate. Use the complete digest from the existing caller harness.
ANCHORS['PDP6-GCC-RUNTIME-OPTIONAL-20261205-V171A.json']=V['DOMAINS'][1][-1]
NAMES=('libp10heap-arena-v1.a','libp10stdio-v1.a','libp10stdio-v2.a','libp10stdio-v3.a')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir();private=cand.parent;bin=prefix/'bin';lib=prefix/LIB
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,build,hist=[load(M/n,h) for n,h in ANCHORS.items()];optional=load(Path(build['work'])/'optional.json',build['reports']['optional.json']);expected_candidate='26b3f10b55b89e41fa6c885f7966460f861e966bb7f19c68e0c07c7433babc70';paths={};archives={};archive_rows=[];headers=hist['header_sha256']
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h and sha(cand/'bin'/k)==h,'tool identity '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(expected_candidate if k.endswith('/cc1') else h),'installation identity '+k)
        for k,h in headers.items():require(sha(prefix/k)==sha(cand/k)==h,'header '+k)
        for k,h in archive_hashes.items():require(sha(k)==h,'archive drift '+str(k))
    archive_hashes={}
    for version,pfx in (('baseline',prefix),('candidate',cand)):
        driver=pfx/'bin/pdp10-dec-none-gcc';selected=Path(subprocess.check_output([driver,'-print-prog-name=cc1'],text=True).strip()).resolve();require(selected==(pfx/LIB/'cc1').resolve(),'actual cc1 '+version)
        paths[version]={k.removeprefix(str(LIB)+'/'):prefix/k for k in live['installed_sha256'] if k.startswith(str(LIB)+'/') and k.endswith('.a')}
    for r in optional['rows']:
        k=r['archive'];name=Path(k).name
        if name not in NAMES:continue
        base=Path(r['current_path']);new=private/('raw' if k.startswith('raw72/') else 'native')/name;require(sha(base)==r['current_sha256'],'correct baseline archive '+k);paths['baseline'][k]=base;paths['candidate'][k]=new
        olda,newa=O['archive'](base),O['archive'](new);require(set(olda['index'])==set(newa['index']) and len(olda['members'])==len(newa['members'])==1,'export/member domain '+k)
        def size(arc):return [sum(len(o[x]) if x!='bss' else o[x] for o in arc['members'].values()) for x in ('text','data','bss')]
        installed=O['archive'](lib/k);x,y,z=size(installed),size(olda),size(newa);require(y[1:]==z[1:] and z[0]<y[0],'candidate archive size '+k);archive_rows.append(dict(archive=k,installed=x,baseline=y,candidate=z,delta=[b-a for a,b in zip(y,z)],baseline_sha256=sha(base),candidate_sha256=sha(new)))
    require(len(archive_rows)==8,'archive comparison extent')
    for version,mapping in paths.items():
        archives[version]={k:O['archive'](v) for k,v in mapping.items()};archive_hashes.update({v:sha(v) for v in mapping.values()})
    bind();old=Path.home()/'tmp'/V['DOMAINS'][1][2];crt,abort=old/'crt.dobj',old/'abort.dobj';require(sha(crt)==hist['crt_sha256'] and sha(abort)==hist['abort_fixture_sha256'],'startup fixtures');require(len(hist['rows'])==102,'caller extent')
    state=dict(state='RUNNING',planned=102,completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state)
    def task(r):
        bits,arch,opt,tag=(r[k] for k in ('bits','arch','opt','tag'));cell='%d-%s-%s-%s'%(bits,arch,opt,tag);d=w/cell;d.mkdir();row=dict(cell=cell,status='FAIL')
        try:
            src=old/cell/'oracle.c';require(sha(src)==r['input_sha256'],'historical source');f=d/'oracle.c';f.write_bytes(src.read_bytes());raw='raw72/' if bits==72 else '';target=r['tested'][0]['archive'];keys=list(dict.fromkeys([target]+(['freestanding/libp10stdio-v2.a'] if tag=='console' else [])+[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']));names=[x['name'] for x in r['tested']]
            for version,pfx in (('baseline',prefix),('candidate',cand)):
                t=d/version;t.mkdir();obj=t/'oracle.dobj';env=dict(os.environ,PDP10_PREFIX=str(pfx),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
                for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
                args=['-march='+arch,'-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding','-I',pfx/'pdp10-dec-none/include','-I',ROOT/'support/include'];L['run']([pfx/'bin/pdp10-dec-none-gcc',*args,'-c',f,'-o',obj],t/'compile.log',env);roots=[crt,obj,abort];L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',t/'guest.dxr','-M',t/'guest.map',*roots,*[paths[version][k] for k in keys]],t/'link.log',env);arcs={k:archives[version][k] for k in keys};addr,link=C['replay'](roots,arcs,t,names,False)
                for n in names:require([target,arcs[target]['index'][n]] in link['selected'],'wrong provider '+n)
                logs=C['execute'](bin,t,t/'guest.dxr',addr,env,False);words=O['words'](t/'guest.dxr');size=[words[2]>>18,(words[1]>>18)-(words[2]>>18),words[1]&0o777777];steps=int((t/'aap.log').read_text().splitlines()[0].split()[-1]);row[version]=dict(object_sha256=sha(obj),resident_words=sum(size),words=size,steps=steps,**link,**logs)
            row.update(status='PASS',source_sha256=sha(f),resident_delta=row['candidate']['resident_words']-row['baseline']['resident_words'],steps_delta=row['candidate']['steps']-row['baseline']['steps'])
        except Exception as e:row.update(error=str(e),traceback=traceback.format_exc())
        return row
    rows=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,hist['rows']):
            rows.append(r);state.update(completed=len(rows),passed=sum(x['status']=='PASS' for x in rows),failed=sum(x['status']=='FAIL' for x in rows));B['atomic_json'](w/'status.json',state);print(r['cell'],r['status'],r.get('resident_delta'),r.get('steps_delta'),r.get('error',''),flush=True)
    bind();ok=[r for r in rows if r['status']=='PASS'];counts=dict(cells=len(rows),passed=len(ok),failed=len(rows)-len(ok),model_runs=4*len(ok),archive_text_delta=sum(r['delta'][0] for r in archive_rows),resident_delta=sum(r['resident_delta'] for r in ok),steps_delta=sum(r['steps_delta'] for r in ok),larger_images=sum(r['resident_delta']>0 for r in ok),slower_step_counts=sum(r['steps_delta']>0 for r in ok));out=dict(schema='gcc-pdp6-pointer-size-v352',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=expected_candidate,archive_rows=archive_rows,archive_sha256={str(k):v for k,v in archive_hashes.items()},header_sha256=headers,rows=rows,counts=counts,installed_unchanged=True,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(ok)==102 else 'REVIEW_REQUIRED',report_sha256=sha(a.output),counts=counts);B['atomic_json'](w/'status.json',state);print(state,flush=True);require(len(ok)==102,'caller failures')

if __name__=='__main__':main()
