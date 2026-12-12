#!/usr/bin/env python3
"""Bind every current installed G4 member, export and link dependency.

Match historical members by their full export set, not obsolete archive
word offsets. Require a current execution witness for each callable export;
unchanged data/exclusions retain the explicit historical disposition.
Rebuild the independent two-base link oracle for every member/profile.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-callers-v330.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'))
O,sha,require=R['O'],R['sha'],R['require']
OLD='PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json'
V330='PDP6-GCC-PHASE-G-CONSOLIDATION-20261208-V330.json'
STATIC={'excluded-extended','validated-data','unsupported-dummy'}


def member_hash(words,off):
    n=words[off]
    return hashlib.sha256(b''.join(v.to_bytes(8,'little') for v in words[off+1:off+1+n])).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','old-prefix','remaining','headers','console','work','output'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();a.work.mkdir();prefix=a.prefix.resolve();lib=prefix/R['LIB'];oldlib=a.old_prefix.resolve()/R['LIB']
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'installed manifest');install=json.loads((M/R['INSTALL']).read_text())
    for k,h in install['files'].items():require(sha(prefix/k)==h,'installed file '+k)
    require(sha(M/V330)=='d983c76e52e946aea927c0bdcf7128dfd9f000585e6fe43c1ad5ed128bd55d5e','v330 manifest')
    old=json.loads((M/OLD).read_text());v330=json.loads((M/V330).read_text())['g4'];rem=json.loads(a.remaining.read_text());headers=json.loads(a.headers.read_text());console=json.loads(a.console.read_text())
    require(rem['counts']=={'RETAINED_IDENTITY':470} and len(rem['rows'])==470,'remaining evidence')
    require(headers['counts']=={'IDENTICAL':182} and len(headers['rows'])==182,'header evidence')
    require(len(console['rows'])==2 and all(r['status']=='LINK_PASS' for r in console['rows']),'console evidence')
    require(len(v330['rows'])==176 and all(r['status']=='PASS' for r in v330['rows']),'core/optional evidence')
    # The current identity is the union of the actually tested archives.
    hashes={}
    for report in (v330,rem,console):
        for k,h in report['archive_sha256'].items():
            require(k not in hashes or hashes[k]==h,'archive evidence disagreement '+k)
            hashes[k]=h
    require(set(hashes)==set(old['archive_sha256']) and len(hashes)==20,'archive domain')
    archives={};historical={};words={};oldwords={}
    for k,h in hashes.items():
        require(sha(lib/k)==h and sha(oldlib/k)==old['archive_sha256'][k],'archive identity '+k)
        archives[k]=O['archive'](lib/k);historical[k]=O['archive'](oldlib/k)
        words[k]=O['words'](lib/k);oldwords[k]=O['words'](oldlib/k)
        require(set(archives[k]['index'])==set(historical[k]['index']),'changed export domain '+k)
    bin=prefix/'bin';tools={k:sha(bin/k) for k in ('das','dlink','pdp10-dec-none-gcc','pdp6','pdp6-aap-batch-v1','dxrconvert')}
    for report in (v330,rem,console):
        for k,h in report.get('tools_sha256',report.get('tool_sha256',{})).items():require(tools[k]==h,'tool evidence drift '+k)
    evidence=defaultdict(list)
    for r in rem['rows']:
        require(r['status']=='RETAINED_IDENTITY','runtime row')
        for n in r['names']:
            k=r['archive'];off=archives[k]['index'][n];require([k,off] in r['selected'],'runtime provider')
            evidence[k,n].append(r['group']+':'+r['cell'])
    lookup={(r['domain'],r['cell']):r for r in v330['rows']}
    for group,n,folder,count,h in V['DOMAINS']:
        f=M/('PDP6-GCC-RUNTIME-'+n+'.json');require(sha(f)==h,'core/optional manifest')
        hist=json.loads(f.read_text());require(len(hist['rows'])==count,'domain extent')
        for r in hist['rows']:
            cell='%d-%s-%s-%s'%(r['bits'],r['arch'],r['opt'],r['tag']);cur=lookup[group,cell]
            for t in r['tested']:
                k,n=t['archive'],t['name'];off=archives[k]['index'][n]
                require([k,off] in cur['selected'],'core/optional provider')
                evidence[k,n].append(group+':'+cell)
    rows=[];seen=set();jobs=[]
    for r in old['coverage']:
        k,oldoff=r['archive'],r['offset'];names=sorted(r['disposition']);before=historical[k]['members'][oldoff]
        require(member_hash(oldwords[k],oldoff)==r['object_sha256'],'old member identity')
        require({n for n,kind,_,_ in before['symbols'] if kind==1}==set(names),'old export set')
        offsets={archives[k]['index'][n] for n in names};require(len(offsets)==1,'member split '+str(names));off=offsets.pop()
        require((k,off) not in seen,'member merge');seen.add((k,off));cur=archives[k]['members'][off]
        require({n for n,kind,_,_ in cur['symbols'] if kind==1}==set(names),'new export set')
        require(cur['integer_abi']==before['integer_abi'],'changed ABI')
        digest=member_hash(words[k],off);same=digest==r['object_sha256'];ev={}
        for n,status in r['disposition'].items():
            if status in STATIC:require(same,'changed static/excluded member '+n)
            else:
                require(bool(evidence[k,n]),'missing current execution witness '+k+':'+n)
                ev[n]=sorted(set(evidence[k,n]))
        row=dict(archive=k,offset=off,old_offset=oldoff,object_sha256=digest,old_object_sha256=r['object_sha256'],identical=same,disposition=r['disposition'],category=r['category'],execution_witnesses=ev,imports=sorted(n for n,kind,_,_ in cur['symbols'] if kind==2),text=len(cur['text']),data=len(cur['data']),bss=cur['bss'],relocations=len(cur['relocs']),abi=cur['integer_abi'])
        rows.append(row)
        for arch in r['dependency_profiles']:jobs.append((row,arch))
    require(seen=={(k,off) for k,ar in archives.items() for off in ar['members']} and len(rows)==263,'member domain')
    require(len(jobs)==306,'dependency profiles')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(k,None)
    def task(job):
        row,arch=job;k,off=row['archive'],row['offset'];bits=72 if 'raw72/' in k else 71
        names=sorted(row['disposition']);providers=D['profile'](k,arch,bits)
        syms=[D['symbol'](1,1,'g4root',0)]+[D['symbol'](2,0,n,0) for n in names]
        rootwords=D['obj'](1,[D['H']['HALT']]+[0o201040000000]*len(names),[],0,syms,[D['record'](1,i+1,2,0,i+2,0) for i in range(len(names))],1)
        ro=O['object_data'](rootwords);external=k.endswith('libp10stdio-daimos-v1.a')
        d=a.work/'cases'/k/('%06o'%off)/arch;d.mkdir(parents=True);root=d/'root.dobj';D['write'](root,rootwords)
        amap=d/'external.map'
        if external:amap.write_text('%s %o\n'%(D['EXTERNAL'],D['ADDRESS']),encoding='ascii')
        cells=[];result=dict(archive=k,offset=off,arch=arch,bits=bits,root_sha256=sha(root),status='FAIL')
        try:
            for base in (0,0o20):
                want,defs,loaded,deps,edges=D['oracle'](ro,providers,archives,base,external)
                require((loaded[1][0],loaded[1][1])==(k,off),'target not first')
                out=d/('image-%o.dxr'%base);mp=d/('image-%o.map'%base)
                cmd=[bin/'dlink','--integer-abi=%d'%bits,'-b','%o'%base,'-o',out,'-M',mp]
                args=[root,*[lib/x for x in providers]]
                with (d/('link-%o.log'%base)).open('wb') as log:
                    subprocess.run(list(map(str,cmd+(['-A',amap] if external else [])+args)),env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
                require(D['read'](out)==want,'image oracle')
                require({s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())}==defs,'map oracle')
                cell=dict(base=base,image_sha256=sha(out),map_sha256=sha(mp),loaded=[[x,y] for x,y,_ in loaded[1:]],extractions=deps,symbol_relocations=edges)
                if external:
                    bad=d/('missing-%o.dxr'%base)
                    r=subprocess.run(list(map(str,[bin/'dlink','--integer-abi=71','-b','%o'%base,'-o',bad,*args])),env=env,capture_output=True,timeout=30)
                    log=d/('negative-%o.log'%base);log.write_bytes(r.stdout+r.stderr)
                    require(r.returncode!=0 and not bad.exists() and b'dsys_writechar' in log.read_bytes(),'missing external accepted')
                    cell['negative_sha256']=sha(log)
                cells.append(cell)
            result.update(status='PASS',cells=cells)
        except Exception as e:result.update(error=str(e),cells=cells)
        print(k,off,arch,result['status'],result.get('error',''),flush=True)
        return result
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:links=list(pool.map(task,jobs))
    for k,h in hashes.items():require(sha(lib/k)==h,'archive changed during run')
    for k,h in tools.items():require(sha(bin/k)==h,'tool changed during run')
    counts=Counter(r['status'] for r in links);report=dict(schema='gcc-pdp6-runtime-members-v331',script_sha256=sha(__file__),evidence_sha256={str(x):sha(x) for x in (M/OLD,M/V330,a.remaining,a.headers,a.console)},archive_sha256=hashes,tools_sha256=tools,member_instances=len(rows),identical_members=sum(r['identical'] for r in rows),changed_members=sum(not r['identical'] for r in rows),export_instances=sum(len(r['disposition']) for r in rows),callable_export_instances=sum(len(r['execution_witnesses']) for r in rows),static_export_instances=sum(len(r['disposition'])-len(r['execution_witnesses']) for r in rows),profile_counts=dict(counts),links=sum(len(r['cells']) for r in links),external_negative_cases=sum('negative_sha256' in c for r in links for c in r['cells']),members=rows,dependency_profiles=links,source_rebuild_complete=False,full_phase_g_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(counts=={'PASS':306} and report['links']==612 and report['external_negative_cases']==4,'dependency link rebind')

if __name__=='__main__':main()
