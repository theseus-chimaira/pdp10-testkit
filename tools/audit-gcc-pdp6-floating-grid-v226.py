#!/usr/bin/env python3
"""Rebind F77/F115 translation units to v225, replay only changed cells.

Preserve original compile flags, link order, retained guest identities,
archive choices, and independent linked image reconstruction.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
N=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-rebind-v226.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(G[k] for k in ('C','O','sha','require','L','guest'))
PARENT=N['PARENT']


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','runtime-report','frame-work','fold-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=6);a=p.parse_args();w=a.work;w.mkdir();prior=load(PARENT)
    require(sha(PARENT)=='6d3029ec66aa5083306bb3f7676c6f1eb6bdd51ca576eda2d773df54c9ac2e72','v225 anchor')
    rr=load(a.runtime_report);require(rr['parent_sha256']==sha(PARENT) and rr['script_sha256']==sha(ROOT/'tools/recheck-gcc-pdp6-runtime-v226.py') and rr['archive_sha256']==prior['archive_sha256'],'runtime binding')
    oldfinal=load(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json');require(sha(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json')=='12354b44f05eb2544970f2e45576d3e5edfbd36d0e983f6b1ef36b317eb1ea5a','v221 anchor')
    hf=M/'PDP6-GCC-HOST-REBIND-20261206-V221.json.gz';require(sha(hf)==oldfinal['manifests'][hf.name],'host evidence');host=json.load(gzip.open(hf,'rt'));href={(r['group'],r['cell']):r for r in host['floating_rows']};del host
    f219=M/'PDP6-GCC-FLOATING-REBIND-20261206-V219.json';require(sha(f219)==load(M/'PDP6-GCC-FLOATING-REBIND-FINAL-20261206-V219.json')['manifests'][f219.name],'v219 detail');old=load(f219);refs={(r['group'],r['cell']):r for r in old['rows']}
    sf=M/'PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json';require(sha(sf)==load(M/'PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json')['manifests'][sf.name],'frame detail');scan=load(sf);cref={(r['cell'],r['backend']):r for r in scan['composed']['220b']['guests']};comp=Path((a.frame_work/'composed-v220b.log').read_text().splitlines()[0].split('Evidence: ')[1]);require(sha(comp/'composed-v115.json')==scan['composed']['220b']['report_sha256'],'composed report')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'),P10PERF_AAP_V2='1')
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);require(hashlib.sha256(subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():require(sha(bin/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']};D=C['T']['D'];require(len(refs)==len(href)==126 and set(refs)==set(href),'floating domain')
    def cell(item):
        (group,name),h=item;r=refs[group,name];arch,bits,opt=(r[k] for k in ('arch','bits','opt'));d=w/group/name;d.mkdir(parents=True)
        if group=='fold':
            art=a.fold_root/name;base=art.parent;crt=ROOT/'support/crt0-upstream-v1.s';flags=['-std=gnu99','-march=pdp6','-mlong-long-%dbit'%bits,'-'+opt];known=r['reports']
        else:
            art=comp/name;base=comp/('%d-%s-sources'%(bits,name.split('-')[-1]));crt=comp/'crt-v115.s';flags=['-std=c99','-march='+arch,'-mtune=pdp6','-mlong-long-%dbit'%bits,'-'+opt];known={k:cref[name,k] for k in ('aap','simh')}
        oldobjects=sorted((art/'aap').glob('p10run-*.dobj'));require(len(oldobjects)==len(h['roots']),'root domain');roots=[crt];compiled=[]
        for i,ref in enumerate(oldobjects):
            require(sha(ref)==h['roots'][i]['object_sha256'],'old root '+str(ref))
            if i==0:require(sha(crt)==h['roots'][i]['assembly_sha256'],'startup');continue
            stem=ref.name.split('-',2)[2][:-5];src=base/(stem+'.c');prev=art/(stem+'.s');out=d/(stem+'.s');oldsrc=next(x for x in r['compiled'] if x['name']==src.name);require(sha(src)==oldsrc['source_sha256'] and sha(prev)==h['roots'][i]['assembly_sha256'],'old source/asm '+str(src))
            L['run']([bin/'pdp10-dec-none-gcc',*flags,'-S',src,'-o',out],out.with_suffix('.log'),env);roots.append(out);compiled.append(dict(name=src.name,source_sha256=sha(src),assembly_sha256=sha(out),previous_sha256=sha(prev),identical=sha(out)==sha(prev)))
        for k,b in known.items():
            q=art/k;require(sha(q/'guest.report.txt')==b['report_sha256'] and 'result=PASS\n' in (q/'guest.report.txt').read_text(),'prior guest '+str(q));require(sha(q/'guest.dxr')==h['image_sha256']==b['image_sha256'] and sha(q/'guest.map')==h['map_sha256']==b['map_sha256'],'prior image/map '+str(q))
        same=all(x['identical'] for x in compiled);out=dict(group=group,cell=name,arch=arch,bits=bits,opt=opt,compiled=compiled,identical=same)
        if same:out.update(image_sha256=h['image_sha256'],map_sha256=h['map_sha256'],selected=h['selected'],reports=known,roots=h['roots'])
        else:
            # p10run preserves the historical startup and tool options.
            reports={};extra=[]
            if group=='composed':extra=[v for i in range(128) for v in ('--examine','stack_v115_%d'%i)]
            for k in ('aap','simh'):
                rd=d/k;cmd=[bin/'p10run','--machine','pdp6','--emulator',k,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','45','--gcc-extra','-march='+arch,'--gcc-extra','-mlong-long-%dbit'%bits,'--workdir',rd,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0']
                L['run']([*cmd,*(extra if k=='aap' else []),*roots],d/(k+'.log'),env);rep=rd/'guest.report.txt';require('result=PASS\n' in rep.read_text(),'changed guest '+str(rd));reports[k]=dict(report_sha256=sha(rep),image_sha256=sha(rd/'guest.dxr'),map_sha256=sha(rd/'guest.map'))
            objfiles=sorted((d/'aap').glob('p10run-*.dobj'));require(len(objfiles)==len(roots),'current root domain');arc=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a';objs,selected,defs=O['resolve']([O['object_data'](O['words'](p)) for p in objfiles],{arc:arcs[arc]});tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000);want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
            for k in ('aap','simh'):
                rd=d/k;require(list(O['words'](rd/'guest.dxr'))==want and addr=={s:int(v,8) for s,v in (l.split() for l in (rd/'guest.map').read_text().splitlines())},'changed linked image '+str(rd));require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'entry')
            out.update(image_sha256=reports['aap']['image_sha256'],map_sha256=reports['aap']['map_sha256'],selected=[list(x) for x in selected],reports=reports,roots=[dict(assembly_sha256=sha(s),object_sha256=sha(o)) for s,o in zip(roots,objfiles)],linked_words=[tw,dw,bw]);print('Changed PASS',group,name,flush=True)
        return out
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(cell,sorted(href.items())))
    require(bind()==drift,'source change during replay');n=sum(not r['identical'] for r in rows)
    result=dict(schema='gcc-pdp6-floating-grid-v226',parent_sha256=sha(PARENT),runtime_report_sha256=sha(a.runtime_report),old_host_sha256=sha(hf),script_sha256=sha(Path(__file__)),retained_source_drift=drift,cc1_sha256=sha(lib/'cc1'),rows=rows,identical=126-n,changed=n,guest_runs=2*n,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',126-n,'identical;',n,'changed;',2*n,'new guests',flush=True)


if __name__=='__main__':main()
