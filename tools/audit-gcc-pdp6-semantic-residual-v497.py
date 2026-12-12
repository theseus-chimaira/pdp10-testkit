#!/usr/bin/env python3
"""Execute independent per-alternative oracles for the nine v342 gaps.

Use the exact current sequences already emitted at v334, independently
construct the expected arithmetic/field results, and exercise both models.
Do not change the compiler or classify a bounded result as full context.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
A=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-carry-overlap-v248.py'))
D=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-div-literal-v240.py'))
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,require,C,O,guest=A['sha'],A['require'],A['C'],A['O'],A['guest']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','printers','printer_report'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();bin=prefix/'bin';tmp=Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp'));lock=tmp/'gcc-phase-g-semantic-residual-v497.lock'
    with lock.open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=dict(schema='gcc-pdp6-semantic-residual-v497',pid=os.getpid(),state='RUNNING',started=B['now'](),completed=0,planned=0)
        def save():B['atomic_json'](w/'status.json',state)
        require(not (w/'status.json').exists(),'work already used');save()
        try:
            def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
            v342=load(M/'PDP6-GCC-PHASE-G-REMAINING-SEMANTIC-20261208-V342.json','86e392b37ef3853bc5ace7b8ba3b981d74f4f44986587f6e66fda5b15095a72c')
            v334=load(M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json','49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5')
            v309=load(M/'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json','c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd')
            v295=load(M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json','c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b')
            v261=load(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json','a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986')
            deployment=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
            anchor=load(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
            hist=load(M/'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json','44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548')
            historical=load(Path(hist['work'])/'result.json',hist['report_sha256'])
            prior={r['cell']:r for r in historical['rows']}
            require(len(prior)==50 and not historical['errors'],'prior residual extent')
            v342['tool_sha256']={k:h for k,h in anchor['tool_sha256'].items() if k!='kcc'}
            v342['installed_sha256']=deployment['installed_files']
            def bind():
                for k,h in v342['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
                for k,h in v342['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
            bind();wanted={(r['code'],r['alternative']):r['id'] for g in v342['groups'] for r in g['paths'] if r['state']=='ORACLE_OR_CONTEXT_MISSING'};require(set(wanted)=={(134,0),(135,0),(135,1),(136,0),(136,1),(184,2),(424,0),(424,1),(427,0)},'residual path domain')
            env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=str(tmp))
            for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
            def run(cmd,log):
                with log.open('wb') as f:subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            sw=a.printers;replay=json.loads(a.printer_report.read_text())
            require(replay['compiler_sha256']==deployment['compiler_sha256'] and replay['counts']=={'PASS_EXACT':6},'current printer extent')
            require(replay['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-residual-printers-v496.py'),'printer script')
            profiles={(r['domain'],r['family'],r['profile']):r for r in replay['rows']}
            # Bind exact historical oracle implementations through ancestry.
            anchors=dict(v261['manifest_sha256'],**v261['manifests'])
            for n in ('PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json','PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'):anchors.update(load(M/n,anchors[n])['manifests'])
            car=load(M/'PDP6-GCC-CARRY-OVERLAP-20261207-V248.json',anchors['PDP6-GCC-CARRY-OVERLAP-20261207-V248.json']);div=load(M/'PDP6-GCC-DIV-LITERAL-REGRESSION-20261206-V240.json',anchors['PDP6-GCC-DIV-LITERAL-REGRESSION-20261206-V240.json']);sub=load(Path(v295['private_work'])/'subreg-v265-current.json',v295['reports']['subreg-v265-current.json'])
            for r,n in ((car,'test-gcc-pdp6-carry-overlap-v248.py'),(div,'test-gcc-pdp6-div-literal-v240.py'),(sub,'test-gcc-pdp6-subreg-repair-v265.py')):require(sha(ROOT/'tools'/n)==r['script_sha256'],'oracle identity '+n)
            jobs=[]
            def add(name,bits,code,alt,text,checks,negative=False):
                require(checks>0 and (code,alt) in wanted,'job extent');jobs.append(dict(cell=name,bits=bits,code=code,alternative=alt,source=text,checks=checks,negative=negative))
            rows=A['specs']();require(rows==car['cases'],'carry operand domain')
            for n in ('new-base-71','new-pdp6-72'):
                bits=int(n.split('-')[-1]);r=next(x for x in car['profiles'] if x['profile']==n);q=profiles['tail','carry',n];d=sw/'tail/carry'/n
                require(sha(d/'probe.gdb')==r['script_sha256']==q['script_sha256'] and sha(d/'printer.s')==r['printer_sha256']==q['printer_sha256'] and sha(d/'probe.dobj')==r['object_sha256']==q['object_sha256'],'carry profile identity');require(sha(d/'gdb.log')==q['log_sha256'],'carry log')
                obs=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')];require(obs==r['observed'],'carry observations');lines=(d/'printer.s').read_text().splitlines();groups=defaultdict(list);off=0;words=[];rel=[]
                for i,c in enumerate(rows):
                    _,code,ok,alt=obs[i];require(code==c['code'] and bool(ok)==(not c['unsafe']),'carry constraint');
                    if not ok:continue
                    ew,er=A['expected_words'](c,'new',off);seq=lines[off:off+len(ew)];require(len(seq)==len(ew),'carry sequence');off+=len(ew);words.extend(ew);rel.extend(er);groups[code,alt].extend((c,seq,b,m,v) for b,m,v in A['values'](c))
                obj=O['object_data'](O['words'](d/'probe.dobj'));require(off==len(lines) and list(obj['text'])==words and sorted(obj['relocs'])==sorted(rel),'carry encoding');require(len(groups)==5,'carry path coverage')
                for (code,alt),g in groups.items():
                    for i in range(0,len(g),120):part=g[i:i+120];add('carry-%s-%d-%d-%03d'%(n,code,alt,i//120),bits,code,alt,A['V']['harness'](part),len(part))
                    add('carry-%s-%d-%d-neg'%(n,code,alt),bits,code,alt,A['V']['harness'](g[:1],True),1,True)
            for arch in ('base','pdp6'):
                n='new-'+arch;r=next(x for x in div['profiles'] if x['tag']=='new' and x['arch']==arch);q=profiles['tail','div',n];d=sw/'tail/div'/n
                require(sha(d/'probe.gdb')==r['script_sha256']==q['script_sha256'] and sha(d/'printer.s')==r['printer_sha256']==q['printer_sha256'] and sha(d/'probe.dobj')==r['object_sha256']==q['object_sha256'],'DIV profile');rr=list(D['cases']());lines=(d/'printer.s').read_text().splitlines();require(len(rr)==len(lines)==18,'DIV cases');text,num=D['oracle'](rr,lines);require(num==126,'DIV arithmetic checks');add('div-'+arch,71,184,2,text,num)
            require(sub['rows']==S['cases'](),'SUBREG operand domain')
            for n in ('pdp6-71','pdp6-72'):
                bits=int(n.split('-')[-1]);r=next(x for x in sub['profiles'] if x['profile']==n);q=profiles['focused','subreg-v265-current',n];d=sw/'focused/subreg-v265-current'/n
                require(sha(d/'probe.gdb')==r['script_sha256']==q['script_sha256'] and sha(d/'gdb.log')==q['log_sha256'],'SUBREG profile');obs=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')];require(obs==r['recognized'],'SUBREG recognition');groups=defaultdict(list)
                for i,code,alt in obs:
                    if (code,alt) not in wanted:continue
                    f=d/('seq-%03d.s'%i);require(sha(f)==r['sequences'][str(i)]==q['sequence_sha256'][f.name],'SUBREG sequence');groups[code,alt].append((sub['rows'][i],f.read_text()))
                require(set(groups)=={(424,0),(424,1),(427,0)},'SUBREG paths')
                for (code,alt),g in groups.items():
                    text,num=S['harness'](g);add('subreg-%s-%d-%d'%(n,code,alt),bits,code,alt,text,num)
                    text,num=S['harness'](g[:1],True);add('subreg-%s-%d-%d-neg'%(n,code,alt),bits,code,alt,text,num,True)
            require({(j['code'],j['alternative']) for j in jobs if not j['negative']}==set(wanted),'job coverage');state['planned']=len(jobs);save();print('RUN',len(jobs),'targeted guest groups covering nine paths',flush=True)
            def execute(j):
                bind();d=w/j['cell'];d.mkdir();src=d/'oracle.s';src.write_text(j['source']);roots=[]
                for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                    o=d/('%d.dobj'%i);run([bin/'das','-c','-o',o,s],d/('%d-as.log'%i));roots.append(o)
                run([bin/'dlink','--integer-abi=%d'%j['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots],d/'link.log');addr,link=C['replay'](roots,{},d,(),False);want=(1,1) if j['negative'] else (0,0)
                old=prior[j['cell']];origin=Path(hist['work'])/j['cell']
                require(sha(src)==old['source_sha256']==sha(origin/'oracle.s') and [sha(o) for o in roots]==old['objects'],'exact source/roots')
                require(all(old[k]==v for k,v in link.items()) and list(want)==old['expected'],'exact image/map')
                G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
                G['verify_logs'](origin,addr,('aap.log','simh.log'),list(want),[old['aap_log_sha256'],old['simh_log_sha256']])
                logs={k:old[k] for k in ('aap_log_sha256','simh_log_sha256')}
                return dict({k:v for k,v in j.items() if k!='source'},status='PASS',expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in roots],**link,**logs)
            results=[];errors=[]
            def checked(j):
                try:return execute(j),None
                except Exception as e:return None,dict(cell=j['cell'],error=str(e),traceback=traceback.format_exc())
            with ThreadPoolExecutor(max_workers=2) as pool:
                for row,error in pool.map(checked,jobs):
                    if row:results.append(row);print('PASS',row['cell'],flush=True)
                    else:errors.append(error);print('REVIEW_REQUIRED',error['cell'],error['error'],flush=True)
                    state.update(completed=len(results)+len(errors),passed=len(results),failed=len(errors));save()
            bind();covered={(r['code'],r['alternative']) for r in results if not r['negative']};report=dict(schema='gcc-pdp6-semantic-residual-v497',parent_sha256='86e392b37ef3853bc5ace7b8ba3b981d74f4f44986587f6e66fda5b15095a72c',script_sha256=sha(__file__),rows=results,errors=errors,planned=len(jobs),covered_paths=sorted(wanted[k] for k in covered),fresh_model_runs=0,retained_model_runs=2*len(results),compiler_sha256=deployment["compiler_sha256"],printer_report_sha256=sha(a.printer_report),negative_model_runs=2*sum(r['negative'] for r in results),positive_checks=2*sum(r['checks'] for r in results if not r['negative']),full_context_complete=False,classification_changed=False,tool_sha256=v342['tool_sha256'])
            B['atomic_json'](w/'result.json',report);state.update(state='COMPLETE' if not errors and covered==set(wanted) else 'REVIEW_REQUIRED',finished=B['now'](),report_sha256=sha(w/'result.json'));save();print('END',state['state'],len(results),'/',len(jobs),flush=True)
        except BaseException as e:
            state.update(state='REVIEW_REQUIRED',error=str(e),finished=B['now']());save();raise

if __name__=='__main__':main()
