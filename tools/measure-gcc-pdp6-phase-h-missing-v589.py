#!/usr/bin/env python3
"""Fill only the 100 missing optimization cells of V587.

Reuse the source, compiler options, startup, archive selection, independent
link replay and SIMH check. Record the same AAP V3 timing contract as V588.
Keep failures without stopping the remaining matrix.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/measure-gcc-pdp6-phase-h-v588.py'))
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,L=C['O'],C['L']
sha,require,load=(V[k] for k in ('sha','require','load'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args();a.work.mkdir()
    parent=load(M/V['PARENT'],V['PARENT_SHA'])
    gate=load(M/'PDP6-GCC-PHASE-G-FINAL-20261209-V586.json',V['GATE_SHA'])
    dn='PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'
    dep=load(M/dn,gate['parents'][dn])
    prefix=a.prefix.resolve();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    for n,h in dep['installed_files'].items():require(sha(prefix/n)==h,'install '+n)
    for n,h in dep['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/n)==h,'source '+n)
    tools={n:sha(bin/n) for n in ('das','dlink','dxrconvert','pdp6','pdp6-aap-batch-v1')}
    require(tools['pdp6-aap-batch-v1']==V['PROBE_SHA'],'AAP')
    v581=load(M/'PDP6-GCC-PHASE-G5-CONTROL-20261209-V581.json',
              '0e9383bc74ff7147f3f68de3fc9e330f9f25fe5e4148ce6fbe742160b66498f2')
    require(tools==v581['tool_sha256'],'tool identity')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH',
              'CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1',
              'P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],
                 env=env,text=True).strip()).resolve()==(lib/'cc1').resolve(),'cc1 selection')
    cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus')
    srcs={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
    require(len(srcs)==924,'natural corpus')
    crt,abort=a.work/'crt.dobj',a.work/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        require(sha(src)==v581['source_sha256'][str(src.relative_to(ROOT))],'startup source')
        L['run']([bin/'das','-F','-C','-O',obj,src],a.work/(obj.stem+'.log'),env)
    jobs=[]
    for group in parent['rows']:
        variants=group['variants'];oldopt=next(iter(variants));r=variants[oldopt]
        common={tuple(x for x in q['args'] if not re.fullmatch(r'-O[012s]',x)) for q in variants.values()}
        require(len(common)==1,'option mismatch')
        src=srcs[r['cell']]
        require(sha(src['source'])==r['source_sha256']==src['source_sha256'],'source binding')
        for opt in V['OPTS']:
            if opt in variants:continue
            args=[('-'+opt) if x=='-'+oldopt else x for x in r['args']]
            cell=re.sub(r'-(O0|O1|O2|Os)(?=-|$)','-'+opt,r['cell'],count=1)
            jobs.append((group,cell,opt,args,src))
    require(len(jobs)==100 and len({j[1] for j in jobs})==100,'missing extent')
    arcs={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            raw='raw72/' if bits==72 else ''
            for n in (raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'):
                if n not in arcs:arcs[n]=O['archive'](lib/n)
    def task(job):
        group,cell,opt,args,src=job;d=a.work/cell;d.mkdir()
        r=dict(cell=cell,test=group['test'],arch=group['arch'],bits=group['bits'],opt=opt,
               args=args,source_sha256=src['source_sha256'],status='FAIL')
        try:
            asm,obj=d/'oracle.s',d/'oracle.dobj'
            L['run']([bin/'pdp10-dec-none-gcc',*args,src['source'],'-o',asm],d/'compile.log',env)
            L['run']([bin/'das','-B','-F','-C','-o',obj,asm],d/'assemble.log',env)
            raw='raw72/' if group['bits']==72 else ''
            names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if group['arch']=='pdp6' else '')+raw+'libgcc.a')
            roots=[crt,obj,abort];image=d/'guest.dxr';mp=d/'guest.map'
            L['run']([bin/'dlink','--integer-abi=%d'%group['bits'],'-b','1000','-o',image,
                      '-M',mp,*roots,*[lib/n for n in names]],d/'link.log',env)
            addr,link=C['replay'](roots,{n:arcs[n] for n in names},d,(),False)
            r.update(assembly_sha256=sha(asm),object_sha256=sha(obj),**link)
            words=O['words'](image);total,bss=words[1]>>18,words[1]&0o777777;text=words[2]>>18
            r['image_words']=[text,total-text,bss]
            addresses=[addr[n] for n in ('__test_exit','fail_id')]
            req=d/'request.txt'
            req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%
                           (image,'\n'.join('%o'%x for x in addresses)),encoding='ascii')
            log=d/'aap-profile.log'
            with log.open('wb') as out:
                proc=subprocess.run([bin/'pdp6-aap-batch-v1',req],env=dict(env,P10PERF_AAP_V3='1'),
                                    stdout=out,stderr=subprocess.STDOUT,timeout=240)
            require(proc.returncode==0,'AAP exit')
            result=log.read_text()
            stops=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',result,re.M)
            require(len(stops)==1,'AAP halt')
            r.update(V['parse_profile'](result,int(stops[0]),addresses),
                     profile_sha256=sha(log),request_sha256=sha(req))
            # Existing independent SIMH checks, without a second AAP run.
            im=d/'guest.simh';ini=d/'guest.ini'
            L['run']([bin/'dxrconvert','--simh','-b','1000','--no-go',image,im],d/'convert.log',env)
            ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%im+
                           ''.join('echo CHECK %s\nexamine %o\n'%(n,addr[n]) for n in ('__test_exit','fail_id'))+'quit\n')
            L['run']([bin/'pdp6',ini],d/'simh.log',env)
            # Feed the existing log checker only its three documented AAP
            # result lines; preserve the complete profiler log separately.
            (d/'aap.log').write_text('\n'.join(l for l in result.splitlines() if l.startswith('P10RUN_'))+'\n')
            r['logs']=C['verify_logs'](d,addr,0)
            r['status']='PASS'
        except Exception as exc:
            r['error']=str(exc)
        return r
    rows=[]
    with (a.work/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futures=[pool.submit(task,j) for j in jobs]
        for fut in as_completed(futures):
            r=fut.result();rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%10==0 or r['status']!='PASS':
                print('progress',len(rows),'/',len(jobs),r['cell'],r['status'],r.get('error',''),flush=True)
    for n,h in tools.items():require(sha(bin/n)==h,'tool drift '+n)
    counts=Counter(r['status'] for r in rows)
    result=dict(schema='gcc-pdp6-phase-h-missing-v589',parent_sha256=V['PARENT_SHA'],
                script_sha256=sha(__file__),compiler_sha256=parent['compiler_sha256'],
                profiler_sha256=V['PROBE_SHA'],timing_runner_sha256=sha(ROOT/'tools/measure-gcc-pdp6-phase-h-v588.py'),
                work=str(a.work),counts=dict(counts),rows=rows,missing_cells_complete=counts=={'PASS':100},
                phase_h_complete=False,scope='Only missing GCC cells; same source/options except optimization, independent link replay, AAP V3 and SIMH.')
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),flush=True)


if __name__=='__main__':main()
