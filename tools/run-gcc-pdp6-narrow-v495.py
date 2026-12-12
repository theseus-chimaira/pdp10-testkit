#!/usr/bin/env python3
"""Rebind the ten remaining v261 narrow/scalar semantic groups.

Read-only qualification of installed tools. Historical oracle and context
classification remain unchanged. Preserve exact links and run the natural
scalar regression with the current compiler. Stop on any identity drift.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-reprint-v261.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
W=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-scalar-width-guards-v258.py'))
N=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-scalar-precision-recheck-v260.py'))
sha,require=R['sha'],R['require']
C,O,guest=S['C'],S['O'],S['guest']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc=lib/'cc1'
    lock=Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp'))/'gcc-phase-g-narrow-v495.lock'
    with lock.open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=dict(schema='gcc-pdp6-narrow-v495',pid=os.getpid(),state='RUNNING',started=B['now'](),stages={n:'PENDING' for n in ('preflight','narrow','width','natural','final')})
        def save():B['atomic_json'](w/'status.json',state)
        def stage(n,fn):
            state['stages'][n]='RUNNING';save();print('RUN',n,flush=True)
            result=fn();f=w/(n+'.json');B['atomic_json'](f,result);state['stages'][n]='PASS';state.setdefault('reports',{})[n]=sha(f);save();print('PASS',n,flush=True);return result
        require(not (w/'status.json').exists(),'work already used');save()
        try:
            def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
            deployment=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
            anchor=load(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
            historical=load(M/'PDP6-GCC-PHASE-G-SEMANTIC-20261208-V340.json','8442058e6e6b4eb4a41fa0491d07ec7666b411c3db700ea46396fdd780513d51')
            live=dict(tool_sha256={k:h for k,h in anchor['tool_sha256'].items() if k!='kcc'},installed_sha256=deployment['installed_files'],bounded_original_groups=historical['bounded_original_groups'])
            prior=load(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json','a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986')
            def bind():
                for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
                for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
            def old(n):return load(M/n,prior['manifest_sha256'][n])
            env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=str(lock.parent))
            for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
            def run(cmd,log,cwd=None):
                with log.open('wb') as f:subprocess.run(cmd,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=300)
            def preflight():
                bind();require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc.resolve(),'driver cc1')
                candidate=load(M/'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json','c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7')
                inv=load(Path(candidate['reports']['inventory']['path']),candidate['reports']['inventory']['sha256'])
                build=Path(deployment['work'])/'build-v489/gcc'
                for k,h in deployment['generated_sha256'].items():
                    require(sha(build/k)==h==candidate['generated_sha256'][k],'generated '+k)
                # The MD source has not changed since v429. Check the
                # actual canonical source and its live checkout.
                md=Path(deployment['work'])/'source-v489/gcc/config/pdp10/pdp10.md'
                require(sha(md)==sha(Path(candidate['work'])/'source-v429/gcc/config/pdp10/pdp10.md')==sha(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'),'MD source')
                defs={g['code']:d for d in inv['definitions'] for g in d.get('generated',[])};groups=[g for g in prior['semantic_ledger'] if g['semantic_complete'] and g['original_id'] not in live['bounded_original_groups']];require(len(groups)==10,'remaining group extent')
                for g in groups:
                    for r in g['paths']:require(defs[r['code']]['sha256']==r['definition_sha256'] and any(t['index']==r['alternative'] for t in defs[r['code']]['alternatives']),'changed definition '+r['id'])
                for k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):require(sha(bin/k)==prior['tools_sha256'][k],'model '+k)
                return dict(groups=[g['original_id'] for g in groups],tool_sha256=live['tool_sha256'],cc1_sha256=sha(cc))
            pf=stage('preflight',preflight)
            parent=old('PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json');base=Path(parent['private_work'])
            def replay_family(fam,tag,folder,driver):
                bind();ref=old(tag);require(sha(ROOT/'tools'/driver)==ref['script_sha256'],'historical script');src=base/folder;dest=w/fam;dest.mkdir();rows=N['cases']() if fam=='narrow' else W['cases']();profiles=[]
                require(rows==ref['rows'],'historical operand domain')
                def printer(pr):
                    n=pr['profile'];arch,bits=n.split('-');s=src/n;d=dest/n;d.mkdir()
                    for f,k in (('probe.gdb','script_sha256'),('printer.s','printer_sha256'),('seed.s','seed_sha256'),('probe.dobj','object_sha256'),('gdb.log','log_sha256')):require(sha(s/f)==pr[k],'prior '+str(s/f))
                    for f in ('probe.gdb','seed.c'):(d/f).write_bytes((s/f).read_bytes())
                    gen=N if fam=='narrow' else W;require((s/'probe.gdb').read_text()==gen['script'](arch,int(bits),rows),'original generator')
                    run(['gdb','-nx','-batch','-x','probe.gdb',cc],d/'gdb.log',d);log=(d/'gdb.log').read_text();require('exited normally' in log and 'Python Exception' not in log and R['cases'](log)==R['cases']((s/'gdb.log').read_text()),'recognizer delta '+n)
                    require(sha(d/'seed.s')==pr['seed_sha256'] and sha(d/'printer.s')==pr['printer_sha256'],'printer/seed delta '+n)
                    if fam=='width':
                        run([cc,'-quiet','-march='+arch,'-mlong-long-%sbit'%bits,'-O2','seed.c','-o','plain.s'],d/'plain.log',d)
                        printed,words,prices=W['parse_print'](d,rows);require({str(k):v for k,v in prices.items()}==pr['prices'],'price delta')
                    else:words=[N['words'](c) for c in rows]
                    (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes());run([bin/'das','-c','-o',d/'probe.dobj',d/'wrapped.s'],d/'as.log');data=O['object_data'](O['words'](d/'probe.dobj'));require(sha(d/'probe.dobj')==pr['object_sha256'] and list(data['text'])==words and not data['relocs'] and not data['data'] and not data['bss'],'encoded words '+n)
                    print('PASS',fam,'printer',n,flush=True);return dict(profile=n,cases=len(rows),log_sha256=sha(d/'gdb.log'),object_sha256=sha(d/'probe.dobj'))
                with ThreadPoolExecutor(max_workers=2) as ex:profiles=list(ex.map(printer,ref['profiles']))
                def cell(r):
                    n=r['cell'];s=src/n;d=dest/'guests'/n;d.mkdir(parents=True);roots=[s/('%d.dobj'%i) for i in range(len(r['objects']))];require([sha(f) for f in roots]==r['objects'] and sha(s/'oracle.s')==r['source_sha256'],'guest roots '+n);require(sha(s/'guest.dxr')==r['image_sha256'] and sha(s/'guest.map')==r['map_sha256'],'prior image '+n)
                    run([bin/'dlink','--integer-abi='+r['profile'].split('-')[-1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots],d/'link.log');addr,link=C['replay'](roots,{},d,(),False);require(all(link[k]==r[k] for k in link),'link delta '+n);G['verify_logs'](s,addr,('aap.log','simh.log'),r['expected'],[r['aap_log_sha256'],r['simh_log_sha256']]);return dict(cell=n,status='IDENTICAL',expected=r['expected'],**link)
                with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(cell,ref['guests']))
                require(len(guests)==(100 if fam=='narrow' else 224),'guest extent');bind();return dict(profiles=profiles,guests=guests,retained_model_runs=2*len(guests),retained_negative_runs=2*sum(g['expected']!=[0,0] for g in guests),fresh_model_runs=0)
            narrow=stage('narrow',lambda:replay_family('narrow','PDP6-GCC-NARROW-ADDRESS-20261207-V258.json','narrow-r2-v258','test-gcc-pdp6-narrow-address-v258.py'))
            width=stage('width',lambda:replay_family('width','PDP6-GCC-SCALAR-WIDTH-GUARDS-20261207-V258.json','width-guards-r3-v258','test-gcc-pdp6-scalar-width-guards-v258.py'))
            def natural():
                bind();ref=old('PDP6-GCC-NARROW-PRECISION-RECHECK-20261207-V260.json');fixture=S['FIXTURE'];require(sha(fixture)==ref['fixture_sha256'],'fixture');dest=w/'natural';dest.mkdir()
                def cell(r):
                    bits,arch,opt=(r[k] for k in ('bits','arch','opt'));d=dest/r['cell'];d.mkdir();src=d/'oracle.c';src.write_bytes(fixture.read_bytes());require(sha(src)==r['input_sha256'],'input')
                    cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',src,'-o'];run(cmd+[d/'oracle.s'],d/'compile.log');run(cmd+[d/'annotated.s','-dp'],d/'annotate.log')
                    roots=[d/'crt.dobj',d/'oracle.dobj']
                    for o,s in zip(roots,(ROOT/'support/crt0-upstream-v1.s',d/'oracle.s')):run([bin/'das','-F','-C','-O',o,s],o.with_suffix('.log'))
                    raw='raw72/' if bits==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');run([bin/'dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in keys]],d/'link.log');addr,link=C['replay'](roots,{k:O['archive'](lib/k) for k in keys},d,(),False);logs=guest(bin,d,addr,env,(0,0),False);print('PASS natural',r['cell'],flush=True);return dict(cell=r['cell'],status='PASS',object_sha256=sha(roots[1]),assembly_sha256=sha(d/'oracle.s'),annotated_sha256=sha(d/'annotated.s'),object_identical=sha(roots[1])==r['object_sha256'],**link,**logs)
                with ThreadPoolExecutor(max_workers=2) as ex:rows=list(ex.map(cell,ref['rows']))
                require(len(rows)==16,'natural domain');bind();return dict(rows=rows,fresh_model_runs=32)
            nat=stage('natural',natural)
            def final():
                bind();require(narrow['retained_model_runs']+width['retained_model_runs']==648 and nat['fresh_model_runs']==32,'final extent');return dict(groups=pf['groups'],retained_model_runs=648,fresh_model_runs=32,full_context_complete=False,classification_changed=False,tool_sha256=live['tool_sha256'],installed_sha256=live['installed_sha256'],script_sha256=sha(__file__))
            stage('final',final);state.update(state='COMPLETE',finished=B['now']());save();print('END COMPLETE',flush=True)
        except BaseException as e:
            for n,v in state['stages'].items():
                if v=='RUNNING':state['stages'][n]='REVIEW_REQUIRED'
            state.update(state='REVIEW_REQUIRED',error=str(e),finished=B['now']());save();raise

if __name__=='__main__':main()
