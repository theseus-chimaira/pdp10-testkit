#!/usr/bin/env python3
"""Bind the v140 split-pair RAM regression repair to targeted evidence.

Recompile the retained natural grid to identify exactly which previous
assemblies require requalification. Do not equate an assembly comparison
with a new guest run, or claim that retained archives were rebuilt.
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
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
sha,require=V['sha'],V['require']
PARENT=M/'PDP6-GCC-FLOATING-REBIND-FINAL-20261206-V219.json'
SOURCE='pdp10-gcc/gcc/config/pdp10/pdp10.c'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','artifact-root','evidence','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8);a=p.parse_args();w=a.work;w.mkdir();e=a.evidence;root=ROOT.parent
    prior=load(PARENT);require(sha(PARENT)=='cbdd822048b01169bc8461d83a6e6db0158ff73f50e7b0a3a579024d073c67cd','v219 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    require(sha(e/'pdp10-before-v220.c')==prior['source_sha256'][SOURCE],'original source')
    require(sha(root/SOURCE)==sha(e/'pdp10-v220a.c'),'tested source identity')
    sources=dict(prior['source_sha256']);sources[SOURCE]=sha(root/SOURCE)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';oldlib=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=sha(lib/'cc1');require(sha(oldlib/'cc1')==prior['driver_selection']['cc1'] and cc1!=sha(oldlib/'cc1'),'compiler identities')
    require(cc1==sha(e/'build-v220b/gcc/cc1'),'build identity')
    for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==sha(a.old_prefix/'bin'/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==sha(oldlib/n)==h,'installed archive drift '+n)
    v205=load(M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json');generated=v205['generated']
    for n,h in generated.items():require(sha(e/'build-v220b/gcc'/n)==h,'generated drift '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    for arch in ('base','pdp6'):
        for bits in (71,72):
            args=[a.prefix/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits]
            for k,h in dict(prior['driver_selection'],cc1=cc1).items():
                f=Path(subprocess.check_output([*args,'-print-prog-name='+k],env=env,text=True).strip()).resolve();require(f.is_relative_to(a.prefix.resolve()) and sha(f)==h,'driver '+k)
            n=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a';f=Path(subprocess.check_output([*args,'-print-libgcc-file-name'],env=env,text=True).strip()).resolve();require(f.is_relative_to(a.prefix.resolve()) and sha(f)==prior['archive_sha256'][n],'driver archive')
    # The F115 workload was actually executed in both private builds.
    reports={}
    for tag in ('220a','220b'):
        pth=Path((e/('composed-v'+tag+'.log')).read_text().splitlines()[0].split('Evidence: ')[1]);j=load(pth/'composed-v115.json');require(len(j['rows'])==48,'composed cells')
        rows=[]
        for d in sorted(pth.glob('current-*')):
            if not d.is_dir():continue
            for backend in ('aap','simh'):
                r=d/backend/'guest.report.txt';require('result=PASS\n' in r.read_text(),'composed guest '+str(r))
                rows.append(dict(cell=d.name,backend=backend,report_sha256=sha(r),image_sha256=sha(r.parent/'guest.dxr'),map_sha256=sha(r.parent/'guest.map')))
            require(rows[-2]['image_sha256']==rows[-1]['image_sha256'],'dual model image')
        require(len(rows)==96,'composed guest count');reports[tag]=dict(report=j,report_sha256=sha(pth/'composed-v115.json'),guests=rows)
    require(reports['220a']['report']==reports['220b']['report'],'independent build cost mismatch')
    require([(r['image_sha256'],r['map_sha256']) for r in reports['220a']['guests']]==[(r['image_sha256'],r['map_sha256']) for r in reports['220b']['guests']],'independent build image mismatch')
    # Preserve all v140 assertions, including negative old-compiler
    # controls and actual volatile pointer/access/metadata checks.
    target={}
    for kind,count,guests in (('pair',76,136),('field',80,160)):
        bybuild={}
        for tag in ('220a','220b'):
            f=e/(kind+'-v'+tag)/'results-v140.json';j=load(f);rows=j['results'];require(len(rows)==count and all(r['status']=='PASS' for r in rows) and sum(len(r['checks']) for r in rows)==guests,'v140 regression '+kind)
            require(j['cc1_sha256']==sha(e/('prefix-v'+tag)/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'),'v140 compiler '+kind)
            bybuild[tag]=dict(sha256=sha(f),rows=rows)
        if kind=='pair':
            for left,right in zip(bybuild['220a']['rows'],bybuild['220b']['rows']):
                require({k:v for k,v in left.items() if k!='initial_rtl_sha256'}=={k:v for k,v in right.items() if k!='initial_rtl_sha256'},'pair evidence mismatch')
                # Raw dumps carry process-local tree pointers and raw
                # CONST_DOUBLE host representations. Retain their full
                # hashes; do not normalize unknown numeric fields. The
                # fixture's specific RTL/access assertions and complete
                # target assembly are compared above.
                for tag,r in (('220a',left),('220b',right)):
                    f=e/(kind+'-v'+tag)/r['name']/(r['fixture']+'.00.rtl');require(sha(f)==r['initial_rtl_sha256'],'RTL artifact drift')
        else:require(bybuild['220a']['rows']==bybuild['220b']['rows'],'targeted build evidence mismatch '+kind)
        target[kind]=bybuild
    # Recompile exactly the v208 natural domain. Historical include
    # profiles are preserved, and all old artifacts are hash checked.
    v208=load(M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json');j205=load(M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json');j206=load(M/'PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json');j207=load(M/'PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json')
    require(sha(M/V['MAIN'])==j205['manifests'][V['MAIN']],'main ledger')
    include=set()
    for n in ('PDP6-GCC-AC0-PACKED-20261205-V186.json','PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json','PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        include.update(tuple(r[k] for k in ('bits','arch','opt','fixture')) for r in load(M/n)['rows'])
    require(len(include)==148,'include domain');jobs=[]
    for r in load(M/V['MAIN'])['rows']:
        ver=r['artifact_origin'];name='%s%d-%s-%s-%s'%('' if ver.endswith('-extra') else 'candidate-',r['bits'],r['arch'],r['opt'],Path(r['fixture']).stem);jobs.append(('main-'+name,r,a.artifact_root/V['ORIGINS'][ver]/name))
    for n,b,tag in V['EXTRA']:
        parent=j207 if tag=='rh18' else j206 if tag=='sc-root' else j205
        require(sha(M/n)==parent['manifests'][n],'extra ledger')
        for r in load(M/n)['rows']:
            ident=('%s-'%r['kind'] if 'kind' in r else '')+'%d-%s-%s'%(r['bits'],r['arch'],r['opt']);jobs.append((tag+'-'+ident,r,a.artifact_root/b/ident))
    require(len(jobs)==924 and len({j[0] for j in jobs})==924,'natural domain')
    def run(job):
        name,r,old=job;dst=w/name;dst.mkdir();src=dst/'oracle.c'
        for fn,k in V['ARTIFACTS']:require(sha(old/fn)==r[k],'old artifact identity '+str(old/fn))
        src.write_bytes((old/'oracle.c').read_bytes())
        args=['-march='+r['arch'],'-mlong-long-%dbit'%r['bits'],'-std=c99','-'+r['opt'],'-fno-builtin','-fno-common','-ffreestanding']
        if name.startswith('main-'):
            args+=['-I',str(ROOT/'support/gcc'),'-I',str(ROOT/'support/common')]
            if tuple(r[k] for k in ('bits','arch','opt','fixture')) in include:args+=['-I',str(ROOT/'support/include')]
        with (dst/'compile.log').open('wb') as log:subprocess.run([a.prefix/'bin/pdp10-dec-none-gcc',*args,'-S','oracle.c','-o','oracle.s'],cwd=dst,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        h=sha(dst/'oracle.s');return dict(cell=name,old_assembly_sha256=r['assembly_sha256'],assembly_sha256=h,source_sha256=sha(src),identical=h==r['assembly_sha256'],bits=r['bits'],arch=r['arch'],opt=r['opt'],origin=str(old),fixture=r.get('fixture',r.get('kind',name)))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,jobs))
    changed=[r for r in rows if not r['identical']];print('Natural assembly scan:',len(rows)-len(changed),'identical;',len(changed),'changed',flush=True)
    for n,h in sources.items():require(sha(root/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-frame-repair-v220b',parent_sha256=sha(PARENT),source_sha256=sources,old_source_sha256=prior['source_sha256'][SOURCE],tools_sha256=prior['tools_sha256'],archive_sha256=prior['archive_sha256'],generated=generated,driver_selection=dict(prior['driver_selection'],cc1=cc1),script_sha256=sha(Path(__file__)),composed=reports,targeted=target,natural_rows=rows,natural_changed=len(changed),natural_identical=len(rows)-len(changed),changed_fixtures=dict(Counter(r['fixture'] for r in changed)),changed_opts=dict(Counter(r['opt'] for r in changed)),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')


if __name__=='__main__':main()
