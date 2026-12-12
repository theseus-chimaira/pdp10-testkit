#!/usr/bin/env python3
"""Compare optimized KCC native71 with the frozen GCC Phase H O1 corpus."""
import argparse, collections, concurrent.futures, hashlib, json, os, re, runpy, shutil, subprocess, sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--jobs',type=int,default=4)
a=p.parse_args();root=a.root.resolve();w=a.work.resolve();w.mkdir();sys.path.insert(0,str(root/'tools'))
V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));R=runpy.run_path(str(root/'tools/run-tests.py'));O,L=C['O'],C['L'];sha,require,load=(V[k] for k in ('sha','require','load'))
M=root/'manifests';matrix=load(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json','ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9');current=load(M/'PDP6-GCC-PHASE-H-SHORT-FOLDS-20261210-V979.json','81cbc2d5a2eeb0586cd75ad4c1e221c283a7b2b99f22b8523c48494be5bd1beb');dep=json.loads((M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json').read_text());prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';kcc=Path('/home/theseus/tmp/kcc-ibp-null-v658.UmZGvF4V/build-v658/kcc');lib=prefix/'lib/kcc';archive=lib/'freestanding/libp10c-v2.a';require(sha(kcc)=='200f6bff1112e9f0758c176aab97a47f712870fd003722c7291481a4a9629050','KCC identity');require(sha(b/'pdp6-aap-batch-v1')==V['PROBE_SHA'],'AAP identity');require(all(sha(prefix/n)==h for n,h in current['installed_files'].items()),'GCC installed identity');cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus');srcs={r['source_sha256']:Path(r['source']) for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'),KCC_LIBDIR=str(lib));
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3','KCC_INCLUDE_DIR','KCC_FREESTANDING_DIR'):env.pop(k,None)
control=Path.home()/'tmp/gcc-phase-h-v589.yIKLP0/run';crt,abort=control/'crt.dobj',control/'abort.dobj';arcs={str(archive):O['archive'](archive)}
anchors={str(p):sha(Path(p)) for p in (kcc,'/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992',b/'dlink',b/'dxrconvert',b/'pdp6',b/'pdp6-aap-batch-v1',crt,abort,archive)}
# Freeze the KCC headers and runtime files that can participate in a run.
for p in sorted(lib.rglob('*')):
    if p.is_file():anchors[str(p)]=sha(p)
for path in ('support/kcc','support/common'):
    for p in sorted((root/path).rglob('*')):
        if p.is_file():anchors[str(p)]=sha(p)

def run(cmd,log,cwd=None,timeout=60,extra_env=None):
    with log.open('wb') as f:subprocess.run([str(x) for x in cmd],cwd=cwd,env=env if extra_env is None else extra_env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)

baseline=load(Path('/home/theseus/tmp/gcc-phase-h-short-ea-v980.kfxEOp/baseline-v985/report.json'),'a65d29ac7e37a449b7e84f948c2119ca80057f23af3195222450409fb8c6c763')
controls={x['cell']:x for x in baseline['rows']}
selected={x['cell'] for x in current['kcc_comparisons']}
assert len(selected)==80
def task(g):
    v=g['variants']['O1'];c=controls[v['cell']];v=dict(v,ticks=c['ticks'],resident_words=sum(c['image_words']),stack_peak=c['stack_peak']);r=dict(cell=v['cell'],test=g['test'],arch=g['arch'],bits=g['bits'],gcc_ticks=v['ticks'],gcc_resident_words=v['resident_words'],gcc_stack_peak=v['stack_peak'],source_sha256=v['source_sha256'])
    if g['bits']!=71:return dict(r,status='ABI_INCOMPATIBLE',reason='KCC native71, GCC raw72; no equivalence inferred')
    d=w/v['cell'];d.mkdir();src=srcs[v['source_sha256']];require(sha(src)==v['source_sha256'],'source hash');shutil.copyfile(src,d/'oracle.c');assert sha(d/'oracle.c')==v['source_sha256']
    args=['-S','-v=nostats','-Pgnu99','-x='+g['arch'],'-I'+str(root/'support/kcc'),'-I'+str(root/'support/common'),'-I'+str(lib/'include'),'-R=unit','oracle.c'];r['kcc_args']=args
    stage='COMPILE'
    try:
        run([kcc,*args],d/'compile.log',d);asm=d/'unit.s';require(asm.is_file(),'KCC output');R['normalize_kcc_asm_file'](asm,d/'compile.log');s=asm.read_text();r['assembly_sha256']=sha(asm)
        stage='SETUP';require(R['label_exists'](s,'main'),'main missing');require(R['label_exists'](s,'fail_id'),'fail_id missing');require(not R['label_exists'](s,'__test_exit'),'startup mismatch');require(not R['label_exists'](s,'abort'),'abort defined by source')
        fragments,_=R['select_freestanding'](s,'pdp6','kcc');console,_=R['select_console'](s,'pdp6','kcc');require(not console and not R['heap_startup_required'](s,fragments),'runtime setup not equivalent');paths,error=R['kcc_runtime_fragments']('pdp6',R['needed_kcc_runtime_symbols'](s));require(not error,str(error));
        # Shared libc archive is selected by the actual unresolved references;
        # KCC-private arithmetic helpers are bound to existing support fragments.
        paths=list(paths)+[lib/'freestanding'/f for f in fragments if f not in ('p10bytes-v2.s',) and not f.startswith('kcc-libc-')]
        stage='ASSEMBLE';obj=d/'oracle.dobj';run(['/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992','-B','-C','-o',obj,asm],d/'assemble.log',d);roots=[crt,obj,abort];r['object_sha256']=sha(obj);r['runtime_files']=[]
        for i,path in enumerate(dict.fromkeys(paths)):
            require(str(path) in anchors,'runtime anchor '+str(path));o=d/('rt%d.dobj'%i);run(['/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992','-B','-C','-o',o,path],d/('rt%d.log'%i),d);roots.append(o);r['runtime_files'].append(dict(path=str(path),sha256=anchors[str(path)],object_sha256=sha(o)))
        stage='LINK';image=d/'guest.dxr';mp=d/'guest.map';run([b/'dlink','--integer-abi=71','-b','1000','-o',image,'-M',mp,*roots,archive],d/'link.log',d);addr,link=C['replay'](roots,arcs,d,(),False);r.update(link);z=O['words'](image);total,bss=z[1]>>18,z[1]&0o777777;txt=z[2]>>18;r['image_words']=[txt,total-txt,bss];r['resident_words']=total+bss
        stage='AAP';labels=['__test_exit','fail_id'];addresses=[addr[n] for n in labels];req=d/'request.txt';req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(image,'\n'.join('%o'%x for x in addresses)),encoding='ascii');log=d/'aap-profile.log';run([b/'pdp6-aap-batch-v1',req],log,d,240,dict(env,P10PERF_AAP_V3='1'));result=log.read_text();stops=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',result,re.M);require(len(stops)==1,'AAP halt');r.update(V['parse_profile'](result,int(stops[0]),addresses),profile_sha256=sha(log));require(r['stack_capacity']==v['stack_capacity'],'stack extent')
        stage='SIMH';im=d/'guest.simh';ini=d/'guest.ini';run([b/'dxrconvert','--simh','-b','1000','--no-go',image,im],d/'convert.log',d);ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%im+''.join('echo CHECK %s\nexamine %o\n'%(n,addr[n]) for n in labels)+'quit\n');run([b/'pdp6',ini],d/'simh.log',d,240);(d/'aap.log').write_text('\n'.join(l for l in result.splitlines() if l.startswith('P10RUN_'))+'\n');r['logs']=C['verify_logs'](d,addr,0)
        delta=v['ticks']-r['ticks'];r.update(status='PASS',gcc_delta_ticks=delta,gcc_rank='better' if delta<0 else 'worse' if delta>0 else 'equal',gcc_delta_resident_words=v['resident_words']-r['resident_words'],gcc_delta_stack=v['stack_peak']-r['stack_peak'] if r['stack_peak'] is not None else None)
    except Exception as e:r.update(status=stage+'_GAP',error=str(e))
    return r
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex,(w/'progress.jsonl').open('x') as out:
    for f in concurrent.futures.as_completed([ex.submit(task,g) for g in matrix['rows'] if g['variants']['O1']['cell'] in selected]):
        r=f.result();rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
        if r['bits']==71:print(len(rows),r['cell'],r['status'],r.get('gcc_rank',''),r.get('gcc_delta_ticks',''),r.get('error',''),flush=True)
assert len(rows)==80 and all(sha(Path(n))==h for n,h in anchors.items());counts=dict(collections.Counter(r['status'] for r in rows));ranks=dict(collections.Counter(r['gcc_rank'] for r in rows if r['status']=='PASS'));report=dict(assembler_optimization=False,baseline_sha256=sha(Path('/home/theseus/tmp/gcc-phase-h-short-ea-v980.kfxEOp/baseline-v985/report.json')),schema='gcc-pdp6-phase-h-kcc-no-das-fold-v994',parent_sha256=sha(M/'PDP6-GCC-PHASE-H-SHORT-FOLDS-20261210-V979.json'),gcc_o1_matrix_sha256=sha(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'),kcc_sha256=sha(kcc),anchors=anchors,script_sha256=sha(__file__),counts=counts,gcc_o1_rank=ranks,rows=sorted(rows,key=lambda x:x['cell']),scope='Native71 only, exact source and identical startup/profile/stack; both guest oracles required. Other ABI and any failed stage remain gaps; semantic equivalence review remains open.')
(w/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',counts,ranks,flush=True)
