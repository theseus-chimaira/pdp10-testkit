#!/usr/bin/env python3
"""Join the 92 new integer shapes to the retained PDP-6 timing models.

Reuse the actual independent result/PC probes, not opcode averages.
Relocation labels remain in the ledger; unlinked byte pointers receive
only a conditional policy after resolution. No runtime/model changes.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V223.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
B=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-byte-price-v212a.py'))
sha,require=V['sha'],V['require'];WORD,HALF=V['WORD'],V['HALF']
SPECS={
 'indexed':(V['SOURCE'],'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o','word-address-v209'),
 'direct':(ROOT/'misc/compat/test-aap-price-relocation-v216.c','%d %03o %d %06o %012o %012o','relocation-v216'),
 'control':(C['SOURCE'],'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d','control-v210'),
 'byte':(B['SOURCE'],'%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o','byte-v212a')}


def load(p):return json.loads(Path(p).read_text())


def family(f):
    op=int(f[0],8)
    if 0o140<=op<0o200:return 'floating'
    if op in (0o135,0o137):return 'byte'
    if op==0o254 or 0o300<=op<=0o377 or 0o600<=op<=0o677:return 'control'
    return 'indexed' if f[3] else 'direct'


def vectors(kind,f,model,components,ea):
    if kind=='indexed':
        for v,steps in V['cases']([f[:6]]):
            yield v,(v[1],0,model['word_ticks'](v[1],v[2],v[8],v[9],steps))
    elif kind=='direct':
        op,ac=int(f[0],8),f[1];require(f[2:6]==(0,0,'core','none') and op in (0o200,0o404),'direct domain')
        vals=(0,1,WORD,1<<35,(1<<35)-1,0o525252525252,0o252525252525,0o123456701234,HALF,0o777777000001)
        n=0
        for addr in (0o20,0o77,0o377,0o1200,0o37777):
            for i,a in enumerate(vals):
                for b in (a,vals[(i+3)%len(vals)],vals[(i+7)%len(vals)]):
                    yield (n,op,ac,addr,a,b),(op,0,model['word_ticks'](op,ac,a,b,[(addr,None,False)]));n+=1
    elif kind=='control':
        if f[0]=='254':
            # Extend the original one JRST operand to selected full-word
            # index carry patterns and both pointer memory classes.
            require(f[1:3]==(0,1) and f[3]!=0,'JRST domain');x=f[3];n=0
            for index in (0,1,WORD,1<<35,0o777777000001,0o123456543210,0o525252525252,HALF):
                for target in (0o1100,0o37777):
                    for ptr in (0o2000,next(r for r in range(1,16) if r!=x)):
                        y=(ptr-index)&HALF;v=(n,0o254,0,x,1,y,target,ptr,0,0,index,0);steps=[(y,index,True),(target,None,False)];taken,t=C['prediction'](model,0o254,0,0,0,steps,0);yield v,(0o254,int(taken),t);n+=1
        else:
            for v,steps in C['cases']([f]):
                taken,t=C['prediction'](model,v[1],v[2],v[8],v[9],steps,v[-1]);yield v,(v[1],int(taken),t)
    elif kind=='byte':
        # For an unresolved RH18 byte-pointer relocation, cover both
        # disjoint AC and core pointer classes; do not assert its E.
        for v,inner in B['cases']([f]):yield v,(v[1],0,B['predict'](v,inner,components,ea))
    else:raise ValueError(kind)


def check(rows,expected,form):
    pending=dict(expected)
    for r in rows:
        k=int(r['parameter']);got=(int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks']));want=pending.pop(k,None)
        require(r['form']==form and want==got,'case %d: expected %r got %r'%(k,want,got))
    require(not pending,'missing samples %d'%len(pending))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();root=ROOT.parent;prior=load(PARENT);require(sha(PARENT)=='edcfc6590685bfd496723532eff88b08d8249504260ae8ae695337cb62096c40','v223 anchor')
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc=Path(shutil.which('cc')).resolve()
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            current=sha(root/n)
            if current==h:continue
            if n in ('das/Makefile','das/das.c'):
                # Preserve the exact qualified V5 snapshot. V6 development
                # is outside this timing join, even when host-neutral.
                snap=Path.home()/'tmp/gcc-provenance-v223.NnwpbMri/das-v5-preview-v223'/Path(n).name
                require(sha(snap)==h,'frozen V5 source '+n)
                drift[n]=dict(snapshot=str(snap),retained_sha256=h,current_sha256=current)
                continue
            require(n in prior['retained_source_drift'],'new source drift '+n);ref=prior['retained_source_drift'][n]['commit'];repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',str(root/repo),'show',ref+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'frozen source '+n);drift[n]=dict(commit=ref,retained_sha256=h,current_sha256=current)
        for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();ancestry={}
    # Verify the full v223->v221 evidence chain and the old model ledger.
    chain=PARENT
    for version,name in (('223',PARENT.name),('222','PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V222.json'),('221','PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json')):
        f=M/name;require(f==chain or load(chain)['parent_sha256']==sha(f),'lineage '+version);chain=f;j=load(f);ancestry[name]=sha(f)
        for n,h in j['manifests'].items():require(sha(M/n)==h,'evidence '+n);ancestry[n]=h
    old=load(M/'PDP6-GCC-PRICE-LEDGER-FINAL-20261206-V217.json')
    for n,h in old['manifests'].items():require(sha(M/n)==h,'v217 ledger '+n);ancestry[n]=h
    detail=load(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json')
    for key in ('chain_sha256','manifest_sha256','historical_sample_sha256'):
        for n,h in detail[key].items():require(sha(M/n)==h,'historical evidence '+n);ancestry[n]=h
    require(detail['evidence_source_sha256']==old['new_evidence_source_sha256'],'historical source ledger')
    for n,h in old['new_evidence_source_sha256'].items():require(sha(root/n)==h,'historical model source '+n)
    inventory=load(M/'PDP6-GCC-FORM-REBIND-20261206-V221.json');require(len(inventory['forms'])==2253 and inventory['counts']=={'retained-bounded-policy':2141,'pending-v219-form':100,'pending-new-form':12},'inventory domain')
    pending=[tuple(r['form']) for r in inventory['forms'] if r['status']!='retained-bounded-policy'];require(len(pending)==len(set(pending))==112,'pending inventory');groups=defaultdict(list)
    for f in pending:groups[family(f)].append(f)
    require({k:len(v) for k,v in groups.items()}=={'indexed':33,'direct':5,'control':52,'byte':2,'floating':20},'integer domain')
    model=runpy.run_path(str(V['MODEL']));ea=runpy.run_path(str(B['EA']));bm=runpy.run_path(str(B['MODEL']));subprocess.run(['python3',B['MODEL'],'--check',M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv'],check=True);components={(int(op,8),p,d,o,i,r):(x,y) for op,p,d,o,i,r,x,y in bm['derive']()};require(len(components)==400,'byte components')
    cpu=root/'pdp6';inputs=[Path(__file__),V['MODEL'],B['MODEL'],B['EA'],ROOT/'tools/derive-pdp6-transfer-price-v1.py',ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',ROOT/'tools/audit-gcc-pdp6-control-price-v210.py',ROOT/'tools/audit-gcc-pdp6-byte-price-v212a.py',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];inputs += [s[0] for s in SPECS.values()]+sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    a.work.mkdir();reports={};joins=[]
    for kind,(src,fmt,form) in SPECS.items():
        d=a.work/kind;d.mkdir();exe=d/'probe-v224';vec=d/'vectors-v224.txt';samples=d/'samples-v224.tsv';log=d/'probe-v224.log';expected={};ranges={};decoded=defaultdict(list)
        for f in groups[kind]:decoded[f[:6]].append(f)
        with vec.open('x',encoding='ascii') as out:
            for shape,forms in sorted(decoded.items()):
                first=len(expected)
                for v,want in vectors(kind,forms[0],model,components,ea):
                    require(v[0]==len(expected)-first,'local vector key');k=len(expected);expected[k]=want;out.write((fmt%((k,)+v[1:]))+'\n')
                require(len(expected)>first,'empty shape')
                for f in forms:ranges[f]=[first,len(expected)-1]
        subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
        with vec.open('rb') as i,samples.open('xb') as o,log.open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
        with samples.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
        check(rows,expected,form);bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1);controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:])]
        if kind=='control':bad=dict(rows[0]);bad['control_transfer']=str(1-int(bad['control_transfer']));controls.append(('wrong-outcome',[bad]+rows[1:]))
        for n,corrupt in controls:
            try:check(corrupt,expected,form)
            except ValueError:pass
            else:raise ValueError('negative accepted '+kind+' '+n)
        for f,r in sorted(ranges.items()):joins.append(dict(form=list(f),family=kind,sample_range=r,sample_count=r[1]-r[0]+1,status='bounded-conditional-relocation' if f[4]=='relocation-unknown' else 'bounded-formula'))
        reports[kind]=dict(forms=len(groups[kind]),decoded_shapes=len(decoded),samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(samples),probe_sha256=sha(exe),log_sha256=sha(log),negative_controls=[n for n,_ in controls],taken=sum(int(r['control_transfer']) for r in rows));print('PASS',kind,len(groups[kind]),'forms;',len(rows),'intervals',flush=True)
    require(len(joins)==92 and {tuple(r['form']) for r in joins}==set(pending)-set(groups['floating']),'complete integer join');require(bind()==drift,'source change during run')
    for n,h in sources.items():require(sha(root/n)==h,'probe source drift '+n)
    report=dict(schema='gcc-pdp6-integer-join-v224',parent_sha256=sha(PARENT),manifest_sha256=ancestry,retained_source_drift=drift,cc1_sha256=sha(lib/'cc1'),source_sha256=sources,host_cc_sha256=sha(cc),reports=reports,joins=joins,pending_floating=[list(f) for f in groups['floating']],samples=sum(r['samples'] for r in reports.values()),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 92 integer joins;',report['samples'],'intervals; 20 floating joins remain',flush=True)


if __name__=='__main__':main()
