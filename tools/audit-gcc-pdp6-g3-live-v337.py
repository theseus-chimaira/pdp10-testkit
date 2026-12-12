#!/usr/bin/env python3
"""Requalify the bounded G3 relocation fixture and current GCC object domain.

Use the historical independently decoded relocation oracle, not the old
linker as a reference. Run all current C guests on both CPU models.
Do not change any installed tool or runtime archive.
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

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-retry-v336.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
I=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-relocation-inventory-v163.py'))
C,O,L=G['C'],G['O'],G['L']
guest=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))['guest']
sha,require,load=B['sha'],B['require'],B['B']['read_json']
H=I['L']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--candidate-link',type=Path)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    dlink=a.candidate_link.resolve() if a.candidate_link else bin/'dlink'
    link_sha=sha(dlink)
    manifest=B['B']['MANIFEST'];require(sha(manifest)==B['B']['MANIFEST_SHA'],'v334 identity');inst=load(manifest);tools=dict(inst['tool_sha256'],**B['EXTRA'])
    def bind():
        require(sha(dlink)==link_sha,'candidate linker drift')
        for k,h in tools.items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind()
    parents={}
    for n,h in (('PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json','188f6308543404aa7ca28caecc031b2d06864da212f2453b15c7726c04002a7b'),('PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json','cb0eb5e5a092520fa52b33f4042cd10f5740199eb9cf2a5f93a5e4b8bf4fc03f'),('PDP6-GCC-RUNTIME-RECHECK-20261207-V261.json','361af114fb580968e6ef568da5e0b4a11ca3cc0bd9d19f5bbab8d6bc1e7fa70c')):
        require(sha(M/n)==h,'historical manifest '+n);parents[n]=load(M/n)
    inv,hist,prev=parents.values();old=Path.home()/'tmp/gcc-task-g3-reloc-v149.xMuYerb0/lh-replay-r3-v149';fdir=w/'fixtures';fdir.mkdir()
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(cmd,log,accept=True):
        with log.open('wb') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,timeout=120)
        require((r.returncode==0)==accept,'command status '+str(log));return r.returncode
    def assemble(r):
        n=r['fixture'];src=old/(n+'.s');out=fdir/(n+'.dobj');h=hist['fixtures'][n];require(sha(src)==h['source_sha256'] and h['object_sha256']==r['sha256'],'historical source '+n)
        run([bin/'das','-C','-O',out,src],out.with_suffix('.log'));require(sha(out)==r['sha256'],'object delta '+n);return dict(fixture=n,source_sha256=sha(src),object_sha256=sha(out))
    require(len(inv['fixture_objects'])==len(hist['fixtures'])==201,'fixture extent')
    with ThreadPoolExecutor(max_workers=4) as pool:fixtures=list(pool.map(assemble,inv['fixture_objects']))
    print('PASS 201 exact fixture objects',flush=True)
    archives={}
    for n in sorted({r['case'] for r in hist['records'] if '-symbol-' in r['case']}):
        f=fdir/(n+'.darc');run([bin/'darc','-o',f,fdir/(n+'-provider.dobj')],f.with_suffix('.log'));archives[n]=O['archive'](f)
    def link(r):
        n,b=r['case'],r['base'];obj=fdir/(n+'.dobj');paths=[obj];ar={}
        if n in archives:paths.append(fdir/(n+'.darc'));ar={'provider':archives[n]}
        objects,selected,defs=O['resolve']([O['object_data'](O['words'](obj))],ar);oracle,lh,rh=H['expected'](objects,defs,b)
        h=hashlib.sha256(b''.join(v.to_bytes(8,'little') for v in oracle)).hexdigest();accept=lh==0
        require((lh,rh,selected,accept,h)==(r['relative_lh'],r['relative_rh'],[tuple(x) for x in r['selected']],r['expected_accepted'],r['oracle_sha256']),'independent oracle '+n)
        out=fdir/('%s-%o.dxr'%(n,b));log=out.with_suffix('.log');run([dlink,'-b','0%o'%b,'-o',out,*paths],log,accept)
        if accept:require(O['words'](out)==oracle and sha(out)==r['new']['sha256'],'linked image '+n)
        else:require(not out.exists() and 'LH18 relocation needs fixed-base DXR linking' in log.read_text(),'negative control '+n)
        return dict(case=n,base=b,accepted=accept,oracle_sha256=h,log_sha256=sha(log),image_sha256=sha(out) if accept else None)
    with ThreadPoolExecutor(max_workers=4) as pool:links=list(pool.map(link,hist['records']))
    require(len(links)==378,'link extent');print('PASS 378 links',sum(not r['accepted'] for r in links),'expected rejects',flush=True)
    # The original fixed-base guest and MRES companion are distinct tests.
    mres={}
    for n,accept in (('mres-rh',True),('mres-both',False)):
        out=fdir/(n+'.dxr');pkg=fdir/(n+'.package');log=fdir/(n+'-live.log');run([dlink,'-o',out,'-R',pkg,'-N','package','-X','start',fdir/(n+'.dobj')],log,accept)
        if accept:require([sha(out),sha(pkg)]==hist['mres']['new'],'MRES output identity');mres[n]=[sha(out),sha(pkg)]
        else:require(not out.exists() and not pkg.exists(),'partial MRES output');mres[n]='rejected'
    d=w/'lh-guest';d.mkdir();run([dlink,'-b','01000','-o',d/'guest.dxr','-M',d/'guest.map',fdir/'guest.dobj'],d/'link.log');require(sha(d/'guest.dxr')==hist['guest']['sha256'],'fixed-base guest image');
    # Current C objects: new instructions can be valid, but no new
    # relocation kind/form may enter this bounded historical domain.
    gdir=w/'gcc';gdir.mkdir();crt=gdir/'crt.dobj';abort=gdir/'abort.dobj'
    for out,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):run([bin/'das','-F','-C','-O',out,src],out.with_suffix('.log'))
    arc_names={k.removeprefix('lib/gcc-lib/pdp10-dec-none/3.2/') for k in inst['installed_sha256'] if k.endswith('.a') and k.startswith('lib/gcc-lib/pdp10-dec-none/3.2/')};arcs={k:O['archive'](lib/k) for k in arc_names};base={tuple(r['configuration'][k] for k in ('fixture','arch','bits','opt')):r for r in inv['gcc_objects']}
    def cell(r):
        x=r['configuration'];key=tuple(x[k] for k in ('fixture','arch','bits','opt'));old=base[key];n='%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']);d=gdir/n;d.mkdir();src=ROOT/'tests/semantic/regression'/x['fixture'];obj=d/'candidate.dobj';gcc=bin/'pdp10-dec-none-gcc';flags=['-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],*['-I'+str(ROOT/'support'/k) for k in ('gcc','common','include')]]
        run([gcc,*flags,'-c',src,'-o',obj],d/'compile.log');data=I['summarize'](O['words'](obj));require(data['abi']==x['bits'],'ABI '+n);require({(e['name'],e['section']) for e in data['exports']}=={(e['name'],e['section']) for e in old['exports']} and data['imports']==old['imports'],'exports/imports '+n);require(set(data['forms'])<=set(inv['summaries']['gcc']['forms']),'new relocation form '+n)
        raw='raw72/' if x['bits']==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a');roots=[crt,obj,abort];run([dlink,'--integer-abi=%d'%x['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in names]],d/'link.log');addr,link=C['replay'](roots,{k:arcs[k] for k in names},d,(),False);logs=guest(bin,d,addr,env,(0,0),False);return dict(cell=n,configuration=x,source_sha256=sha(src),object=data,identical=sha(obj)==r['object_sha256'],**link,**logs,status='PASS')
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(cell,prev['gcc_objects']):rows.append(r);print('PASS',r['cell'],flush=True)
    require(len(rows)==72,'GCC domain');bind();result=dict(schema='gcc-pdp6-g3-live-v337',script_sha256=sha(__file__),tool_sha256=tools,linker_sha256=link_sha,candidate_link=str(dlink),fixture_objects=fixtures,links=links,mres=mres,fixed_base_guest_identity=hist['guest']['sha256'],gcc=rows,changed_gcc_objects=sum(not r['identical'] for r in rows),fresh_model_runs=144,full_g3_complete=False)
    with a.output.open('x') as out:json.dump(result,out,indent=2,sort_keys=True);out.write('\n')
    print('PASS 72 GCC cells, 144 model runs',flush=True)

if __name__=='__main__':main()
