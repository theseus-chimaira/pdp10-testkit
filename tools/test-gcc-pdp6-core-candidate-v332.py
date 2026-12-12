#!/usr/bin/env python3
"""Compare current shared libc with installed libc on the v330 core matrix.

Use the same exact current GCC caller objects, independent link reconstruction,
and both models for changed images. Measure linked resident words and AAP
steps, not physical hardware timing. Do not modify the installed prefix.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-callers-v330.py'))
O,C,L,sha,require=(R[k] for k in ('O','C','L','sha','require'))
PARENT='PDP6-GCC-PHASE-G-CONSOLIDATION-20261208-V330.json'
PARENT_SHA='d983c76e52e946aea927c0bdcf7128dfd9f000585e6fe43c1ad5ed128bd55d5e'


def extent(path):
    words=O['words'](path)
    return (words[1]>>18)+(words[1]&0o777777)


def steps(path):
    return int(path.read_text().splitlines()[0].split()[-1])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','optional-report','work','output'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin,lib=prefix/'bin',prefix/R['LIB']
    require(sha(M/PARENT)==PARENT_SHA,'v330 parent');parent=json.loads((M/PARENT).read_text());g4=parent['g4'];prior=Path(parent['work'])/'g4-callers-r2'
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'installed manifest');install=json.loads((M/R['INSTALL']).read_text())
    for k,h in install['files'].items():require(sha(prefix/k)==h,'installation drift '+k)
    for k,h in g4['tools_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    for k,h in g4['archive_sha256'].items():require(sha(lib/k)==h,'archive drift '+k)
    histname=V['DOMAINS'][0][1];f=M/('PDP6-GCC-RUNTIME-'+histname+'.json');require(sha(f)==V['DOMAINS'][0][4],'core manifest');hist=json.loads(f.read_text())
    oldroot=Path.home()/'tmp'/V['DOMAINS'][0][2];crt,abort=oldroot/'crt.dobj',oldroot/'abort.dobj';require(sha(crt)==hist['crt_sha256'] and sha(abort)==hist['abort_fixture_sha256'],'root identity')
    optional=json.loads(a.optional_report.read_text());paths={r['archive']:Path(r['current_path']) for r in optional['rows'] if r['archive'].endswith('/libp10c-v2.a')};require(len(paths)==2,'candidate core extent')
    for r in optional['rows']:
        k=r['archive']
        if k in paths:require(sha(paths[k])==r['current_sha256'] and sha(lib/k)==r['installed_sha256'],'core identity')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    oldrows={r['cell']:r for r in g4['rows'] if r['domain']=='core'};require(len(oldrows)==74,'core cells')
    arcs={k:O['archive'](lib/k) for k in g4['archive_sha256']};candidate={k:O['archive'](f) for k,f in paths.items()}
    def task(r):
        b,arch,opt,tag=(r[k] for k in ('bits','arch','opt','tag'));cell='%d-%s-%s-%s'%(b,arch,opt,tag);before=oldrows[cell];old=prior/'core'/cell;d=w/cell;d.mkdir();result=dict(cell=cell,status='FAIL')
        try:
            obj=old/'oracle.dobj';src=old/('oracle.s' if opt=='asm' else 'oracle.c')
            require(sha(obj)==before['object_sha256'] and sha(src)==before['source_sha256'],'caller identity')
            raw='raw72/' if b==72 else '';libc=raw+'freestanding/libp10c-v2.a';key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a';target=r['tested'][0]['archive'];keys=list(dict.fromkeys([target,libc,key]));names=[x['name'] for x in r['tested']]
            roots=[crt,obj,abort];oa,ol=C['replay'](roots,{k:arcs[k] for k in keys},old,names,False)
            require(all(ol[k]==before[k] for k in ('image_sha256','map_sha256','selected')),'prior image');require(C['verify_logs'](old,oa,0)=={k:before[k] for k in ('aap_log_sha256','simh_log_sha256')},'prior logs')
            L['run']([bin/'dlink','--integer-abi=%d'%b,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[paths.get(k,lib/k) for k in keys]],d/'link.log',env)
            newarcs={k:candidate.get(k,arcs[k]) for k in keys};addr,link=C['replay'](roots,newarcs,d,names,False)
            for n in names:require([target,newarcs[target]['index'][n]] in link['selected'],'incorrect provider '+n)
            same=all(link[k]==before[k] for k in ('image_sha256','map_sha256'))
            logs={k:before[k] for k in ('aap_log_sha256','simh_log_sha256')} if same else C['execute'](bin,d,d/'guest.dxr',addr,env,False)
            result.update(status='IDENTITY_PASS' if same else 'FRESH_PASS',tag=tag,old_words=extent(old/'guest.dxr'),new_words=extent(d/'guest.dxr'),old_steps=steps(old/'aap.log'),new_steps=steps((old if same else d)/'aap.log'),object_sha256=sha(obj),**link,**logs)
        except Exception as e:result['error']=str(e)
        print(cell,result['status'],result.get('error',''),flush=True);return result
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,hist['rows']))
    require(len(rows)==74 and len({r['cell'] for r in rows})==74,'matrix extent')
    counts=Counter(r['status'] for r in rows);report=dict(schema='gcc-pdp6-core-candidate-v332',script_sha256=sha(__file__),parent_sha256=PARENT_SHA,optional_report_sha256=sha(a.optional_report),candidate_sha256={k:sha(f) for k,f in paths.items()},rows=rows,counts=dict(counts),fresh_model_runs=2*counts['FRESH_PASS'],retained_model_runs=2*counts['IDENTITY_PASS'],installed_changed=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(not counts['FAIL'],'candidate regression')
    print(dict(counts),flush=True)

if __name__=='__main__':main()
