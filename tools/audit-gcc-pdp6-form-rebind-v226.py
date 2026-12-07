#!/usr/bin/env python3
"""Rebind the emitted ledger after the narrow conversion ISA repair.

The linked grids and runtime must be byte-identical to v221; changed
unlinked hook objects are independently assembled and traced. Reject
all Type 166 long-result opcodes previously misclassified as immediate.
Never treat a normalized FP timing policy as an unnormalized conversion.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
V,O,T,sha,require=F['V'],F['O'],F['T'],F['sha'],F['require']
PARENT=M/'PDP6-GCC-NARROW-FLOAT-FINAL-20261206-V225.json'


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','runtime-report','natural-report','floating-report','host-work','hooks','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir();prior=load(PARENT);require(sha(PARENT)=='6d3029ec66aa5083306bb3f7676c6f1eb6bdd51ca576eda2d773df54c9ac2e72','v225 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    for f,script in ((a.runtime_report,'recheck-gcc-pdp6-runtime-v226.py'),(a.natural_report,'audit-gcc-pdp6-natural-rebind-v226.py'),(a.floating_report,'audit-gcc-pdp6-floating-grid-v226.py')):
        r=load(f);require(r['parent_sha256']==sha(PARENT) and r['script_sha256']==sha(ROOT/'tools'/script),'new audit identity '+script)
        if f==a.runtime_report:require(r['archive_sha256']==prior['archive_sha256'] and r['archive_members']==263 and r['changed_g3_objects']==0,'runtime identity')
        else:require(r['runtime_report_sha256']==sha(a.runtime_report) and r['cc1_sha256']==prior['driver_selection']['cc1'] and r['changed']==0 and r['identical']==(924 if f==a.natural_report else 126),'linked grid identity')
    old221=load(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json');require(sha(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json')=='12354b44f05eb2544970f2e45576d3e5edfbd36d0e983f6b1ef36b317eb1ea5a','v221 anchor')
    hf=M/'PDP6-GCC-HOST-REBIND-20261206-V221.json.gz';require(sha(hf)==old221['manifests'][hf.name],'host evidence');host=json.load(gzip.open(hf,'rt'));linked=Counter({tuple(f):n for f,n in host['forms']});require(not any(f[0] in ('145','155','165','175') for f in linked),'long result in retained linked forms')
    h=load(M/'PDP6-GCC-FORM-REBIND-20261206-V221.json');require(sha(M/'PDP6-GCC-FORM-REBIND-20261206-V221.json')==old221['manifests']['PDP6-GCC-FORM-REBIND-20261206-V221.json'],'old hook ledger');oldhooks={r['cell']:r for r in h['hook_rows']};f219=load(M/'PDP6-GCC-FLOATING-REBIND-20261206-V219.json');oldsrc={r['cell']:r for r in f219['hook_rows']}
    for name in ('natural','floating'):
        report=load(a.natural_report if name=='natural' else a.floating_report);key=lambda r:(r.get('group'),r['cell']);old={key(r):r for r in host[name+'_rows']};require(set(old)=={key(r) for r in report['rows']},'grid membership '+name)
        for r in report['rows']:
            for k in ('image_sha256','map_sha256','selected'):require(r[k]==old[key(r)][k],'linked identity '+name+' '+r['cell'])
    trace=a.host_work/'trace-v221';require(sha(trace)==host['trace_binary_sha256'],'trace identity');del host
    hp=a.hooks/'hooks-v116.json';require(sha(hp)==prior['manifests']['PDP6-GCC-NARROW-FLOAT-HOOKS-20261206-V225.json'],'hook outcomes');hooks=load(hp);require(len(hooks)==16 and sum(len(r['synthetic']) for r in hooks)==384,'hook domain')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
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
    drift=bind();hookrows=[];unlinked=Counter();conversion=Counter()
    for r in hooks:
        if r['arch']=='ka10':continue
        n='%s-%s-%s-%d'%(r['arch'],r['tune'],r['opt'],r['bits']);d=a.work/n;d.mkdir();src=a.hooks/n/'natural-v116.c';asm=d/'natural-v116.s';obj=d/'natural-v116.dobj';require(sha(src)==oldsrc[n]['source_sha256'],'hook source '+n)
        subprocess.run([bin/'pdp10-dec-none-gcc','-march='+r['arch'],'-mtune='+r['tune'],'-'+r['opt'],'-mlong-long-%dbit'%r['bits'],'-S',src,'-o',asm],env=env,check=True,timeout=60);require(sha(asm)==sha(a.hooks/n/asm.name),'current hook assembly')
        subprocess.run([bin/'das','-c','-o',obj,asm],env=env,check=True,timeout=60);oh=sha(obj);log=d/'trace.log'
        with log.open('wb') as out:subprocess.run([trace,'-c','-o',obj,asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==oh,'trace changed object');o=O['object_data'](O['words'](obj));ks,_=T['trace'](log,o['text']+o['data']);require('I' not in ks[len(o['text']):],'instruction in DATA')
        # Do not use the historical FP-immediate reinterpretation.
        rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1};fs=Counter();occ=[]
        for i,(w,k) in enumerate(zip(o['text'],ks)):
            if k!='I':continue
            f=V['classify'](w,i in rels,False);require(f[0] not in ('145','155','165','175'),'unexpected Type 166 long-result opcode');fs[f]+=1
            if f[0]=='144':
                ac=f[1];require(i>=2 and ks[i-1]=='I' and ks[i-2]=='I','conversion prefix');p1,p2=o['text'][i-1],o['text'][i-2];mask=(1<<23)-1
                if i in rels:
                    require(p1==(0o661<<27)|(ac<<23)|0o233000 and p2>>27==0o405 and (p2>>23)&15==ac and p2&mask in (0o777,0o777777),'SF conversion prefix');kind='sf';rel=[x for x in o['relocs'] if x[0]==1 and x[3]==i];require(len(rel)==1,'SF literal relocation');_,typ,target,off,sym,add=rel[0];require(target==1 and 0<=add<len(o['text']) and o['text'][add]==0 and ks[add]!='I','zero literal target')
                else:
                    require(w&mask==ac+1 and p1==(0o201<<27)|((ac+1)<<23) and p2==(0o661<<27)|(ac<<23)|0o233000 and i>=3 and ks[i-3]=='I' and o['text'][i-3]>>27==0o405 and (o['text'][i-3]>>23)&15==ac and o['text'][i-3]&mask in (0o777,0o777777),'DF conversion prefix');kind='df'
                conversion[f]+=1;occ.append(dict(offset=i,form=list(f),kind=kind))
        unlinked.update(fs);hookrows.append(dict(cell=n,assembly_sha256=sha(asm),object_sha256=oh,trace_sha256=sha(log),forms=F['pairs'](fs),old_assembly_equal=sha(asm)==oldhooks[n]['assembly_sha256'],conversion_occurrences=occ))
    require(len(hookrows)==14 and sum(conversion.values())==56,'conversion coverage')
    base=M/'PDP6-GCC-FORM-REBIND-20261206-V224.json';old224=load(M/'PDP6-GCC-INTEGER-JOIN-FINAL-20261206-V224.json');require(sha(base)==old224['manifests'][base.name],'v224 ledger');j=load(base);oldforms={tuple(r['form']):r for r in j['forms']};forms=[]
    for f in sorted(set(linked)|set(unlinked)):
        old=oldforms.get(f);r=dict(old or {},form=list(f),linked_and_runtime_instances=linked[f],hook_unlinked_instances=unlinked[f])
        if f in conversion:
            require(conversion[f]==unlinked[f],'mixed unlinked conversion shape');r['conversion_context_instances']=conversion[f];r['conversion_policy']='V225 exact narrow unsigned conversion sequence; zero literal or cleared low result AC, independent full-sequence samples';r['conversion_evidence']=['PDP6-GCC-NARROW-FLOAT-PRICE-20261206-V225.json','PDP6-PRICE-NARROW-FLOAT-20261206-V225.tsv','PDP6-GCC-NARROW-FLOAT-REGRESSION-20261206-V225.json']
            if not linked[f]:r['status']='qualified-v225-conversion-sequence'
        if not old and f not in conversion:r['status']='pending-new-form';r['family']=V['family'](int(f[0],8))
        require('status' in r,'missing policy');forms.append(r)
    counts=Counter(r['status'] for r in forms);require(bind()==drift,'source change during join')
    result=dict(schema='gcc-pdp6-form-rebind-v226',parent_sha256=sha(PARENT),runtime_report_sha256=sha(a.runtime_report),natural_report_sha256=sha(a.natural_report),floating_report_sha256=sha(a.floating_report),old_host_sha256=sha(hf),old_ledger_sha256=sha(base),script_sha256=sha(Path(__file__)),retained_source_drift=drift,hook_rows=hookrows,forms=forms,counts=dict(counts),policies=j['policies'],removed_forms=[list(f) for f in sorted(set(oldforms)-set(linked)-set(unlinked))],added_forms=[list(f) for f in sorted((set(linked)|set(unlinked))-set(oldforms))],conversion_instances=sum(conversion.values()),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(forms),'forms',dict(counts),'conversion occurrences',sum(conversion.values()),flush=True)


if __name__=='__main__':main()
