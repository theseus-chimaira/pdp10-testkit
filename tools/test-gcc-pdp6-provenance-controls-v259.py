#!/usr/bin/env python3
"""Rebind historical positive producer controls to the exact v252 cc1."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-scalar-decl-v206.py'))
sha,require=V['sha'],V['require']


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2);a=p.parse_args();w=a.work;w.mkdir();ar=a.artifact_root
    prior=load(PARENT);require(sha(PARENT)=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','parent identity')
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gdb=Path(shutil.which('gdb')).resolve()
    ancestry={}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return load(q)
    def check():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1)
                blob=subprocess.check_output(['git','-C',str(ROOT.parent/repo),'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        require(sha(cc1)==prior['driver_selection']['cc1'],'cc1 identity')
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool identity '+n)
        for n,h in prior['archive_sha256'].items():require(sha(cc1.parent/n)==h,'archive '+n)
        return drift
    drift=check()
    old=bound('PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json','PDP6-GCC-DERIVED-TRACE-CONTROLS-20261206-V207.json')
    decl=bound('PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json','PDP6-GCC-SCALAR-DECL-20261206-V206.json')
    split=bound('PDP6-GCC-PACKED-SPLIT-FINAL-20261206-V200B.json','PDP6-GCC-PACKED-SPLIT-INJECTION-20261206-V200B.json')
    derived=bound('PDP6-GCC-SELECTOR-FINAL-20261205-V185A.json','PDP6-GCC-SELECTOR-EMITTER-20261205-V185A.json')
    require(sha(gdb)==old['gdb_sha256']==decl['gdb_sha256']==split['gdb_sha256']==derived['gdb_sha256'],'GDB identity')
    sr=next(x for x in split['rows'] if (x['version'],x['bits'],x['arch'],x['opt'])==('candidate',71,'pdp6','O2'))
    base=ar/'gcc-derived-provenance-v207.BSkyJcPn/trace-controls-v207';rows=[]
    def run(d,script,log):
        with log.open('wb') as out:subprocess.run([gdb,'-nx','-batch','-x',script,cc1],cwd=d,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
        t=log.read_text();require('TRACE_ERROR' not in t and 'Python Exception' not in t,'trace error '+d.name);return t
    for r in old['rows']:
        kind=r['kind'];src=base/kind;d=w/kind;d.mkdir();require(sha(src/'control.gdb')==r['script_sha256'] and sha(src/'control.log')==r['trace_log_sha256'],'old control identity');require(sha(src/'probe.c')==(sr['artifacts']['probe.c'] if kind=='split' else derived['emitter_source_sha256']),'probe source identity')
        for n in ('probe.c','control.gdb'):shutil.copyfile(src/n,d/n)
        t=run(d,d/'control.gdb',d/'control.log');tr=[json.loads(l[6:]) for l in t.splitlines() if l.startswith('TRACE ')];sp=[json.loads(l[6:]) for l in t.splitlines() if l.startswith('SPLIT ')];total=sum(x[-1] for x in tr);require(re.findall(r'^TRACE_DONE (\d+) 0$',t,re.M)==[str(total)],'trace completion');require(sha(d/'probe.s')==r['assembly_sha256'],'control assembly identity')
        if kind=='split':require(total==48 and sum(x[-1] for x in sp)==24 and all(x[0] in (9,18,27) and x[3]==0 for x in sp) and 'INJECT_DONE 24' in t,'split control')
        else:require(total==42 and not sp and all(x[11]==x[12]==1 and x[7]=='REG:2' for x in tr),'derived control')
        require(sp==r['split_rows'],'split contract drift');rows.append(dict(kind=kind,positive_events=r['positive_events'],emitter_calls=total,trace_rows=tr,split_rows=sp,assembly_sha256=sha(d/'probe.s'),script_sha256=sha(d/'control.gdb'),trace_log_sha256=sha(d/'control.log')))
    # The scalar fallback sites must remain observable even if none of
    # the natural test translations reaches them.
    src=ar/'gcc-sc-static-v206.9FO7K1gx/decl-v206/controls';d=w/'fallback';d.mkdir();require(sha(src/'control.gdb')==decl['control']['script_sha256'] and sha(src/'control.c')==decl['control']['source_sha256'],'fallback control input')
    for n in ('control.gdb','control.c'):shutil.copyfile(src/n,d/n)
    t=run(d,d/'control.gdb',d/'control.log');tr=[json.loads(l[6:]) for l in t.splitlines() if l.startswith('TRACE ')];require(tr==decl['control']['rows'] and re.findall(r'^CONTROL (\w+) (\d+)$',t,re.M)==[('narrow','1'),('si','1')] and 'TRACE_DONE 2 0' in t,'fallback control')
    fallback=dict(rows=tr,source_sha256=sha(d/'control.c'),script_sha256=sha(d/'control.gdb'),log_sha256=sha(d/'control.log'))
    def task(r):
        profile=tuple(r['profile']);name='%s-%s-%d'%profile;src=ar/'gcc-sc-static-v206.9FO7K1gx/decl-v206'/name;d=w/name;d.mkdir();require(sha(src/'probe.gdb')==r['script_sha256'] and sha(src/'gdb.log')==r['log_sha256'],'declaration input '+name);require((src/'probe.gdb').read_text()==V['script'](profile) and (src/'probe.c').read_text()==V['SOURCE'],'declaration generator '+name)
        for n in ('probe.c','probe.gdb'):shutil.copyfile(src/n,d/n)
        t=run(d,d/'probe.gdb',d/'gdb.log');found=re.findall(r'^ROW (\d+) (\w+) ([01]) ([01])$',t,re.M);cases=V['CASES'];decls=V['DECLS'];require(len(found)==len(cases)*len(decls),'metadata domain');results=[]
        for i,(mode,addr,typ,flag,off) in enumerate(cases):
            general=int(addr!='nested' and (flag or addr=='frame'));narrow=int(general and mode=='SI' and typ=='char' and off==0);require(found[3*i:3*i+3]==[(str(i),decl,str(general),str(narrow)) for decl in decls],'classifier difference '+name);results.append([i,general,narrow])
        require(results==r['results'],'previous classifier contract');print('PASS declarations',name,flush=True);return dict(profile=list(profile),results=results,script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:dr=list(ex.map(task,decl['rows']))
    require(len(dr)==12 and len(V['CASES'])*len(V['DECLS'])*len(dr)==5832,'declaration coverage');require(check()==drift,'source change during controls')
    result=dict(schema='gcc-pdp6-provenance-controls-v259',retained_source_drift=drift,parent_sha256=sha(PARENT),manifest_sha256=ancestry,cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),rows=rows,fallback=fallback,declaration_rows=dr,declaration_probes=5832,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 24 early splits, 42 derived reconstructions, 2 fallback controls, 5832 declaration probes',flush=True)


if __name__=='__main__':main()
