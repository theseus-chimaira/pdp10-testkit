#!/usr/bin/env python3
"""Rebind all 646 qualified runtime caller images after common libc installation.

Reconstruct old and current links independently. Reuse a guest result only
if its exact complete image/map and model/log identities remain valid.
Changed images reuse the v332 candidate proof or execute on both models.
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
S=runpy.run_path(str(ROOT/'tools/install-gcc-pdp6-core-v333.py'))
R=S['R'];O,C,L,sha,require=(R[k] for k in ('O','C','L','sha','require'))
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-callers-v330.py'))
PARENTS={'PDP6-GCC-PHASE-G-CONSOLIDATION-20261208-V330.json':'d983c76e52e946aea927c0bdcf7128dfd9f000585e6fe43c1ad5ed128bd55d5e','PDP6-GCC-PHASE-G-RUNTIME-20261208-V331.json':'6dcee9956839c8467e38c5347652a1b188c9d7898c6cc3258df735867751833a',S['PARENT']:S['PARENT_SHA']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','install-report','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin,lib=prefix/'bin',prefix/R['LIB']
    parents=[]
    for name,h in PARENTS.items():require(sha(M/name)==h,'parent '+name);parents.append(json.loads((M/name).read_text()))
    v330,v331,v332=parents;install=json.loads(a.install_report.read_text());require(install['parent_sha256']==S['PARENT_SHA'] and install['model_runs']==12 and not install['rollback'],'installation report')
    for k,h in install['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in install['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    for prior in (v330['g4']['tools_sha256'],v331['remaining']['tool_sha256']):
        for k,h in prior.items():require(sha(bin/k)==h,'historical tool drift '+k)
    backup=Path(install['backup']);archives={k:O['archive'](lib/k) for k in v332['installed_archive_sha256']};old={}
    for k,h in v332['installed_archive_sha256'].items():
        rel=str(R['LIB']/k);f=backup/rel if rel in install['files'] else lib/k
        require(sha(f)==h,'baseline archive '+k);old[k]=O['archive'](f)
    jobs=[];candidate={r['cell']:r for r in v332['core']['rows']}
    history={}
    for domain,n,folder,count,h in V['DOMAINS']:
        f=M/('PDP6-GCC-RUNTIME-'+n+'.json');require(sha(f)==h,'historical manifest');m=json.loads(f.read_text());base=Path.home()/'tmp'/folder;crt,abort=base/'crt.dobj',base/'abort.dobj';require(sha(crt)==m['crt_sha256'] and sha(abort)==m['abort_fixture_sha256'],'roots')
        for r in m['rows']:
            b,arch,opt,tag=(r[k] for k in ('bits','arch','opt','tag'));cell='%d-%s-%s-%s'%(b,arch,opt,tag);raw='raw72/' if b==72 else '';target=r['tested'][0]['archive'];keys=list(dict.fromkeys([target]+(['freestanding/libp10stdio-v2.a'] if tag=='console' else [])+[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']));history[domain,cell]=(b,crt,abort,keys,target,[x['name'] for x in r['tested']])
    for r in v330['g4']['rows']:
        group,cell=r['domain'],r['cell'];b,crt,abort,keys,target,names=history[group,cell];d=Path(v330['work'])/'g4-callers-r2'/group/cell
        jobs.append((group,cell,b,[crt,d/'oracle.dobj',abort],keys,target,names,r,d,False,[d/'aap.log',d/'simh.log'],[r['aap_log_sha256'],r['simh_log_sha256']]))
    for r in v331['remaining']['rows']:
        group,cell=r['group'],r['cell'];b=int(cell.split('-')[0]);base=Path(v331['work'])/'remaining-r2';d=base/group/cell;crt=base/(group+'-crt.dobj');require(sha(crt)==v331['remaining']['crt_sha256'][group],'remaining CRT')
        jobs.append((group,cell,b,[crt,d/'oracle.dobj'],r['providers'],r['archive'],r['names'],r,d,r['terminal'],list(map(Path,r['model_log_paths'])),r['model_log_sha256']))
    require(len(jobs)==646 and len({j[:2] for j in jobs})==646,'caller domain')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(j):
        group,cell,b,roots,keys,target,names,r,prior,terminal,logs,hashes=j;d=w/group/cell;d.mkdir(parents=True);result=dict(group=group,cell=cell,status='FAIL')
        try:
            require(sha(roots[1])==r['object_sha256'],'caller object')
            oa,ol=C['replay'](roots,{k:old[k] for k in keys},prior,names,terminal);require(all(ol[k]==r[k] for k in ('image_sha256','map_sha256','selected')),'prior image/map')
            expected=(1,1 if group=='remaining' else 0) if terminal else (0,0)
            require(logs[0].parent==logs[1].parent,'prior log directory');R['verify_logs'](logs[0].parent,oa,tuple(x.name for x in logs),expected,hashes)
            L['run']([bin/'dlink','--integer-abi=%d'%b,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in keys]],d/'link.log',env)
            addr,link=C['replay'](roots,{k:archives[k] for k in keys},d,names,terminal)
            for n in names:require([target,archives[target]['index'][n]] in link['selected'],'wrong provider '+n)
            if all(link[k]==r[k] for k in ('image_sha256','map_sha256')):status='PRIOR_IDENTITY'
            elif group=='core' and candidate[cell]['status']=='FRESH_PASS' and all(link[k]==candidate[cell][k] for k in ('image_sha256','map_sha256','selected')):
                proof=Path(v332['work'])/'core-candidate'/cell;cr=candidate[cell];require(sha(proof/'guest.dxr')==cr['image_sha256'] and sha(proof/'guest.map')==cr['map_sha256'],'candidate image/map')
                logs=[proof/'aap.log',proof/'simh.log'];hashes=[cr['aap_log_sha256'],cr['simh_log_sha256']];R['verify_logs'](proof,addr,('aap.log','simh.log'),expected,hashes);status='CANDIDATE_IDENTITY'
            else:
                if group=='remaining' and terminal:
                    R['R']['execute_terminal'](bin,d,d/'guest.dxr',addr,env);logs=[d/'aap-v169.log',d/'simh-v169.log']
                else:C['execute'](bin,d,d/'guest.dxr',addr,env,terminal);logs=[d/'aap.log',d/'simh.log']
                hashes=[sha(x) for x in logs];R['verify_logs'](d,addr,tuple(x.name for x in logs),expected,hashes);status='FRESH_PASS'
            result.update(status=status,object_sha256=sha(roots[1]),model_log_paths=list(map(str,logs)),model_log_sha256=hashes,**link)
        except Exception as e:result['error']=str(e)
        print(group,cell,result['status'],result.get('error',''),flush=True);return result
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    for k,h in install['installed_sha256'].items():require(sha(prefix/k)==h,'post-run drift '+k)
    for k,h in install['tool_sha256'].items():require(sha(bin/k)==h,'post-run tool drift '+k)
    counts=Counter(r['status'] for r in rows);report=dict(schema='gcc-pdp6-core-deployment-v333',parent_sha256=PARENTS,script_sha256=sha(__file__),install_report_sha256=sha(a.install_report),rows=rows,counts=dict(counts),fresh_model_runs=2*counts['FRESH_PASS'],retained_model_runs=2*(counts['PRIOR_IDENTITY']+counts['CANDIDATE_IDENTITY']))
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(not counts['FAIL'],'deployment caller rebind');print(dict(counts),flush=True)

if __name__=='__main__':main()
