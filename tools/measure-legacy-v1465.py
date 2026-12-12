#!/usr/bin/env python3
"""Measure staged GCC cost-policy changes against the fixed V591 matrix."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json, os, re, runpy, subprocess, sys
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',type=Path,required=True)
p.add_argument('--cc1',type=Path,required=True)
p.add_argument('--work',type=Path,required=True)
p.add_argument('--all',action='store_true')
p.add_argument('--control',nargs=2,required=True,metavar=('REPORT','SHA256'))
p.add_argument('--levels',default='O1,O2,Os')
p.add_argument('--reuse',nargs=2,action='append',default=[],metavar=('REPORT','SHA256'))
a=p.parse_args(); root=a.root.resolve(); w=a.work.resolve(); w.mkdir()
sys.path.insert(0,str(root/'tools'))
V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'))
C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,L=C['O'],C['L']; sha,require,load=(V[k] for k in ('sha','require','load'))
M=root/'manifests'; parent=load(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json','ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9')
dep=load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json',load(M/'PDP6-GCC-PHASE-G-FINAL-20261209-V586.json',V['GATE_SHA'])['parents']['PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'])
prefix=Path(os.environ['PDP10_PREFIX']); b=prefix/'bin'; lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'; driver=b/'pdp10-dec-none-gcc'
current=load(M/'PDP6-GCC-PHASE-H-PRODUCTION-20261211-V1454.json','ab2ae469bedfffb22c1576e8fa4b02005df228a7151377613a360bb2628eac92')
for n,h in current['installed_files'].items():require(sha(prefix/n)==h,'install '+n)
q=current
baseline=load(Path(a.control[0]),a.control[1])
# V1454 postinstallation evidence binds the legacy control to the installed
# clean compiler even though the original measurement used V1434.
require(a.control[1]==current['reports']['legacy-v1442/report.json']['sha256'], 'legacy report identity')
pr=current['reports']['promotion-v1454/report.json']; promotion=load(Path(pr['path']),pr['sha256'])
require(promotion['installed_files']==current['installed_files'],'installed identity')
smoke={r['cell']:r['legacy_object'] for r in promotion['smoke']}
require(len(smoke)==776 and all(smoke.get(r['cell'])==r['object_sha256'] for r in baseline['rows'] if r['status']=='PASS'),'legacy postinstall identity')
require(baseline['assembler_optimization'] is True and baseline['assembler_sha256']==current['assembler_sha256']==sha(b/'das'),'legacy assembler identity')
control_rows={r['cell']:r for r in baseline['rows']};require(len(control_rows)==1024 and all(r['status'] in ('EXACT','PASS','REUSED') for r in control_rows.values()),'complete no-fold baseline')
require(sha(b/'pdp6-aap-batch-v1')==V['PROBE_SHA'],'AAP identity')
cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus')
srcs={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
cc1=a.cc1.resolve(); stage=['-B'+str(cc1.parent)+'/']; require(Path(subprocess.check_output([driver,*stage,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc1,'staged cc1 selection')
control=Path.home()/'tmp/gcc-phase-h-v589.yIKLP0/run';crt,abort=control/'crt.dobj',control/'abort.dobj'
# Retained candidates are reusable only on exact target object identity,
# matching baseline and the same workload/profile/ABI. Recheck the
# report and all retained files supporting the outcome.
reuse={}
for path,digest in a.reuse:
    report=load(Path(path),digest)
    require(report.get('control_sha256')==a.control[1] and report.get('assembler_optimization') is True,'reuse legacy baseline')
    require(report['parent_sha256']==sha(M/'PDP6-GCC-PHASE-H-SHORT-FOLDS-20261210-V979.json'),'reuse parent')
    for r in report['rows']:
        if r['status']=='PASS':
            reuse.setdefault((r['cell'],r['object_sha256']),[]).append((Path(path).parent,r))
arcs={}; jobs=[]
for g in parent['rows']:
    if not a.all and not g['test'].endswith(('indirect-record-index-v1','stack-narrow-array-v1','packed-mixed-align-v1','packed-volatile-array-v188','halfword-member-array-v1','scalar-domain-v172','frame-slots-v176a','scalar-store-v138','dynamic-scalar-member-v1','packed-named-v187','packed-union-width-v192','packed-record-byte-position-v48d','addressed-stack-parm-v60m','packed-unaligned-complex-v1','packed-volatile-grid-v188')):continue
    for level in a.levels.split(','):
        v=g['variants'][level]; s=next(srcs[q['cell']] for q in g['variants'].values() if q['cell'] in srcs)
        require(sha(s['source'])==v['source_sha256']==s['source_sha256'],'source binding')
        c=control_rows[v['cell']]; v=dict(v,object_sha256=c['object_sha256'],image_words=c['image_words'],resident_words=sum(c['image_words']),ticks=c['ticks'],stack_peak=c['stack_peak'])
        raw='raw72/' if g['bits']==72 else ''; names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if g['arch']=='pdp6' else '')+raw+'libgcc.a')
        for n in names:
            if n not in arcs:arcs[n]=O['archive'](lib/n)
        jobs.append((g,v,s,names))

def task(job):
    g,v,s,names=job; d=w/v['cell'];d.mkdir(); r=dict(cell=v['cell'],test=g['test'],arch=g['arch'],bits=g['bits'],status='FAIL')
    try:
        asm,obj=d/'oracle.s',d/'oracle.dobj'; image=d/'guest.dxr'; mp=d/'guest.map'
        L['run']([driver,*stage,*v['args'],s['source'],'-o',asm],d/'compile.log',env)
        L['run']([b/'das','-B','-F','-C','-o',obj,asm],d/'assemble.log',env)
        r.update(object_sha256=sha(obj),assembly_sha256=sha(asm),baseline_object_sha256=v['object_sha256'])
        if r['object_sha256']==v['object_sha256']:
            r.update(status='EXACT',image_words=v['image_words'],ticks=v['ticks'],stack_peak=v['stack_peak'],delta_words=0,delta_ticks=0)
            return r
        roots=[crt,obj,abort];L['run']([b/'dlink','--integer-abi=%d'%g['bits'],'-b','1000','-o',image,'-M',mp,*roots,*[lib/n for n in names]],d/'link.log',env)
        addr,link=C['replay'](roots,{n:arcs[n] for n in names},d,(),False); r.update(**link)
        z=O['words'](image);total,bss=z[1]>>18,z[1]&0o777777;text=z[2]>>18;r['image_words']=[text,total-text,bss]
        for olddir,old in reuse.get((r['cell'],r['object_sha256']),[]):
            olddir=olddir/r['cell']
            if old['image_sha256']!=r['image_sha256'] or old['map_sha256']!=r['map_sha256']:
                continue
            require(sha(olddir/'oracle.dobj')==r['object_sha256'],'retained object')
            require(sha(olddir/'aap-profile.log')==old['profile_sha256'],'retained profile')
            require(sha(olddir/'simh.log')==old['logs']['simh_log_sha256'],'retained SIMH')
            require(sha(olddir/'aap.log')==old['logs']['aap_log_sha256'],'retained AAP')
            require(sha(olddir/'guest.dxr')==r['image_sha256'] and sha(olddir/'guest.map')==r['map_sha256'],'retained link')
            measured=V['parse_profile']((olddir/'aap-profile.log').read_text(),old['steps'],[addr[n] for n in ('__test_exit','fail_id')])
            C['verify_logs'](olddir,addr,0)
            r.update(**measured,status='REUSED',reuse_path=str(olddir),profile_sha256=old['profile_sha256'],logs=old['logs'],delta_words=sum(r['image_words'])-v['resident_words'],delta_ticks=measured['ticks']-v['ticks'],delta_stack=measured['stack_peak']-v['stack_peak'])
            return r
        addresses=[addr[n] for n in ('__test_exit','fail_id')];req=d/'request.txt';req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(image,'\n'.join('%o'%x for x in addresses)),encoding='ascii')
        log=d/'aap-profile.log'
        with log.open('wb') as out:proc=subprocess.run([b/'pdp6-aap-batch-v1',req],env=dict(env,P10PERF_AAP_V3='1'),stdout=out,stderr=subprocess.STDOUT,timeout=240)
        require(proc.returncode==0,'AAP exit'); result=log.read_text(); stops=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',result,re.M);require(len(stops)==1,'AAP halt')
        r.update(V['parse_profile'](result,int(stops[0]),addresses),profile_sha256=sha(log))
        im=d/'guest.simh';ini=d/'guest.ini'; L['run']([b/'dxrconvert','--simh','-b','1000','--no-go',image,im],d/'convert.log',env)
        ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%im+''.join('echo CHECK %s\nexamine %o\n'%(n,addr[n]) for n in ('__test_exit','fail_id'))+'quit\n')
        L['run']([b/'pdp6',ini],d/'simh.log',env);(d/'aap.log').write_text('\n'.join(l for l in result.splitlines() if l.startswith('P10RUN_'))+'\n');r['logs']=C['verify_logs'](d,addr,0)
        r.update(status='PASS',delta_words=sum(r['image_words'])-v['resident_words'],delta_ticks=r['ticks']-v['ticks'],delta_stack=r['stack_peak']-v['stack_peak'])
    except Exception as e:r['error']=str(e)
    return r
rows=[]
with ThreadPoolExecutor(max_workers=4) as pool, (w/'progress.jsonl').open('x') as out:
    for f in as_completed([pool.submit(task,j) for j in jobs]):
        r=f.result();rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
        if len(rows)%10==0 or not a.all or r['status']=='FAIL':print(len(rows),r['cell'],r['status'],r.get('delta_words'),r.get('delta_ticks'),r.get('error',''),flush=True)
summary=dict(Counter(r['status'] for r in rows));result=dict(control_sha256=a.control[1],assembler_optimization=True,assembler_sha256=sha(b/'das'),schema='gcc-pdp6-phase-h-legacy-v1465',cc1=str(cc1),compiler_sha256=sha(cc1),parent_sha256=sha(M/'PDP6-GCC-PHASE-H-SHORT-FOLDS-20261210-V979.json'),rows=sorted(rows,key=lambda r:r['cell']),counts=summary,script_sha256=sha(__file__),scope='Selected optimization levels; exact object or independent link replay and AAP V3/SIMH. No promotion.')
(w/'report.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('RESULT',summary,flush=True)
