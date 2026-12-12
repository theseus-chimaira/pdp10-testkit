#!/usr/bin/env python3
"""Retain qualified results by exact image/map identity after DLINK repair.

No instruction/operand classification is regenerated. Reuse the already
bound roots, runtime providers and machine result markers. Any changed
image or map is a review obligation, not a retained PASS.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-core-deployment-v333.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
O,C,sha,require=R['O'],R['C'],R['sha'],R['require']
G=R['R'];V=R['V'];LIB=G['LIB']
W335=Path.home()/'tmp/gcc-phase-g-background-v335.jsBRTe1X'
W336=Path.home()/'tmp/gcc-phase-g-retry-v336.QJlt1Vj6'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','install-report','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';lib=prefix/LIB
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(f.read_text())
    ins=load(a.install_report,'da782a33cd083b5924cf52c9b3b265ca799c506edcef079a52182c27024f6108');require(ins['state']=='INSTALLED' and not ins['rollback'],'installation state')
    def bind():
        for k,h in ins['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in ins['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind()
    v333=load(M/'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json','334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03');v330,v331,v332=[load(M/n,h) for n,h in R['PARENTS'].items()]
    w333=Path(v333['work']);calls=load(w333/'rebind.json',v333['reports']['rebind.json']);deps=load(w333/'deps.json',v333['reports']['deps.json']);arcs={k:O['archive'](lib/k) for k in deps['archive_sha256']};require(all(arcs[k]['sha256']==h for k,h in deps['archive_sha256'].items()),'runtime identities')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    jobs=[];history={}
    for domain,n,folder,count,h in V['DOMAINS']:
        m=load(M/('PDP6-GCC-RUNTIME-'+n+'.json'),h);base=Path.home()/'tmp'/folder;crt,abort=base/'crt.dobj',base/'abort.dobj';require(sha(crt)==m['crt_sha256'] and sha(abort)==m['abort_fixture_sha256'],'historical roots')
        for r in m['rows']:
            bits,arch,opt,tag=(r[k] for k in ('bits','arch','opt','tag'));cell='%d-%s-%s-%s'%(bits,arch,opt,tag);raw='raw72/' if bits==72 else '';target=r['tested'][0]['archive'];keys=list(dict.fromkeys([target]+(['freestanding/libp10stdio-v2.a'] if tag=='console' else [])+[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']));history[domain,cell]=(bits,crt,abort,keys,[x['name'] for x in r['tested']])
    current={(r['group'],r['cell']):r for r in calls['rows']}
    for r in v330['g4']['rows']:
        group,cell=r['domain'],r['cell'];bits,crt,abort,keys,names=history[group,cell];src=Path(v330['work'])/'g4-callers-r2'/group/cell;proof=current[group,cell];require(sha(src/'oracle.dobj')==proof['object_sha256']==r['object_sha256'],'caller object');jobs.append(('runtime',group+'/'+cell,bits,[crt,src/'oracle.dobj',abort],keys,names,False,proof,(0,0),proof['model_log_paths'],proof['model_log_sha256']))
    for r in v331['remaining']['rows']:
        group,cell=r['group'],r['cell'];base=Path(v331['work'])/'remaining-r2';crt=base/(group+'-crt.dobj');src=base/group/cell;proof=current[group,cell];require(sha(crt)==v331['remaining']['crt_sha256'][group] and sha(src/'oracle.dobj')==proof['object_sha256']==r['object_sha256'],'remaining roots');terminal=r['terminal'];expected=(1,1 if group=='remaining' else 0) if terminal else (0,0);jobs.append(('runtime',group+'/'+cell,int(cell.split('-')[0]),[crt,src/'oracle.dobj'],r['providers'],r['names'],terminal,proof,expected,proof['model_log_paths'],proof['model_log_sha256']))
    require(len(jobs)==646,'runtime extent')
    status=load(W336/'status.json','162102f2f59892bae96a6e82ea15ade7c651395f32a0c2821157e2a95c472362');require(status['state']=='COMPLETE','batch status');reports={};positive=0
    for s in status['stages']:
        n=s['name'];folder=W336 if s['evidence']=='v336-retry' else W335;report=load(folder/(n+'.json'),s['report_sha256']);require(sha(folder/(n+'.log'))==s['log_sha256'] and B['check_report'](n,report)==s['summary'],'batch evidence '+n);reports[n]=s['report_sha256'];positive+=report.get('positive_checks',0)
        if n=='dynamic-rebind':continue
        for r in report.get('guests',report.get('results')):
            natural=n=='copy-eight-natural-v330';cell='%d-%s'%(r['bits'],r['opt']) if natural else r['cell'];bits=r['bits'] if natural else int(r['profile'].split('-')[-1]);d=folder/n/cell;roots=[d/('%d.dobj'%i) for i in range(len(r['objects']))];require([sha(f) for f in roots]==r['objects'] and not r['selected'],'repair roots');require(sha(d/'guest.dxr')==r['image_sha256'] and sha(d/'guest.map')==r['map_sha256'],'repair image');expected=(1,1) if r.get('negative') else (0,0);jobs.append(('repair',n+'/'+cell,bits,roots,[],[],False,r,expected,[str(d/'aap.log'),str(d/'simh.log')],[r['aap_log_sha256'],r['simh_log_sha256']]))
    require(len(jobs)==2046,'repair and runtime extent')
    def run(cmd,log,accept=True):
        with log.open('wb') as f:r=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        require((r.returncode==0)==accept,'link status '+str(log))
    def cell(j):
        domain,n,bits,roots,keys,names,terminal,proof,expected,logs,hashes=j;d=w/domain/n;d.mkdir(parents=True);out=d/'guest.dxr';mp=d/'guest.map'
        run([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',out,'-M',mp,*roots,*[lib/k for k in keys]],d/'link.log');addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,names,terminal);require(all(link[k]==proof[k] for k in ('image_sha256','map_sha256','selected')),'changed image/map '+domain+'/'+n);files=list(map(Path,logs));require(files[0].parent==files[1].parent,'log directory');G['verify_logs'](files[0].parent,addr,tuple(f.name for f in files),expected,hashes);return dict(domain=domain,cell=n,status='IDENTICAL',expected=list(expected),object_sha256=[sha(f) for f in roots],model_log_sha256=hashes,**link)
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(cell,jobs):
            rows.append(r)
            if len(rows)%100==0:print('PASS identity',len(rows),'/',len(jobs),flush=True)
    print('PASS 2046 runtime and repair images',flush=True)
    oldprofiles={(r['archive'],r['offset'],r['arch']):r for r in v331['members']['dependency_profiles']}
    def dep(r):
        k,off,arch,bits=(r[x] for x in ('archive','old_offset','arch','bits'));q=oldprofiles[k,off,arch];prior=Path(v331['work'])/'members/cases'/k/('%06o'%off)/arch;root=prior/'root.dobj';require(sha(root)==q['root_sha256']==r['root_sha256'],'dependency root');d=w/'deps'/k/('%06o'%off)/arch;d.mkdir(parents=True);providers=D['profile'](k,arch,bits);external=k.endswith('libp10stdio-daimos-v1.a');cells=[]
        for c in r['cells']:
            b=c['base'];out=d/('image-%o.dxr'%b);mp=out.with_suffix('.map');opts=[bin/'dlink','--integer-abi=%d'%bits,'-b','%o'%b,'-o',out,'-M',mp];args=[root,*[lib/x for x in providers]];run(opts+(['-A',prior/'external.map'] if external else [])+args,d/('link-%o.log'%b));require(sha(out)==c['image_sha256'] and sha(mp)==c['map_sha256'],'dependency image/map changed');result=dict(base=b,image_sha256=sha(out),map_sha256=sha(mp))
            if external:
                bad=d/('missing-%o.dxr'%b);log=d/('negative-%o.log'%b);run([bin/'dlink','--integer-abi=%d'%bits,'-b','%o'%b,'-o',bad,*args],log,False);require(not bad.exists() and 'dsys_writechar' in log.read_text(),'missing external accepted');result['negative_sha256']=sha(log)
            cells.append(result)
        return dict(archive=k,offset=off,arch=arch,cells=cells,status='IDENTICAL')
    with ThreadPoolExecutor(max_workers=4) as pool:dep_rows=list(pool.map(dep,deps['profiles']))
    require(len(dep_rows)==306 and sum(len(r['cells']) for r in dep_rows)==612,'dependency extent');print('PASS 612 dependency links',flush=True)
    console=[];prior=Path(v331['work'])/'console';roots=[prior/(n+'.dobj') for n in ('crt','abort','syscall')];require([sha(f) for f in roots]==v331['console']['root_sha256'],'console roots')
    for r in deps['console']:
        arch=r['arch'];d=w/'console'/arch;d.mkdir(parents=True);o=prior/arch/'client.dobj';q=next(x for x in v331['console']['rows'] if x['arch']==arch);require(sha(o)==q['object_sha256'],'console object');keys=['freestanding/libp10stdio-daimos-v1.a','freestanding/libp10stdio-v2.a','freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+'libgcc.a'];req=('printf','puts','putchar','vprintf','__p10stdio_vformat_v2');run([bin/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,o,*[lib/k for k in keys]],d/'link.log');_,link=C['replay']([*roots,o],{k:arcs[k] for k in keys},d,req,False);require(all(link[k]==r[k] for k in link),'console link changed');bad=d/'missing.dxr';log=d/'negative.log';run([bin/'dlink','--integer-abi=71','-b','1000','-o',bad,*roots[:2],o,*[lib/k for k in keys]],log,False);require(not bad.exists() and 'dsys_writechar' in log.read_text(),'console negative');console.append(dict(arch=arch,negative_sha256=sha(log),**link,status='IDENTICAL'))
    bind();report=dict(schema='gcc-pdp6-host-link-rebind-v338',script_sha256=sha(__file__),install_sha256=sha(a.install_report),batch_status_sha256=sha(W336/'status.json'),batch_reports=reports,repair_positive_checks=positive,counts=dict(Counter(r['domain'] for r in rows)),rows=rows,dependency_profiles=dep_rows,console=console,retained_model_runs=2*len(rows),fresh_model_runs=0,full_g3_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',report['counts'],report['retained_model_runs'],'retained model runs, 612 dependency links, 2 console links',flush=True)

if __name__=='__main__':main()
