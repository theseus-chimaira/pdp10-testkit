#!/usr/bin/env python3
"""Qualify the nine V582 residual runtime forms with existing V575 probes.
Keep exact encoded words or the resolved literal role, and compare
independent result/PC and timing models for every selected form.
"""
import argparse
from collections import defaultdict, Counter
import csv
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path.home()/"git/pdp10-testkit"
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-direct-policy-v574.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
WORD,HALF=(V[k] for k in ('WORD','HALF'))
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T=F['O'],F['T']
W=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
B=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-byte-price-v212a.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
WM=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
EA=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'))
with (M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv').open() as f:
    components={(int(r['opcode_octal'],8),r['pointer'],r['data'],int(r['outer']),int(r['inner']),int(r['rollover'])):(int(r['width_base_ticks']),int(r['overlap_floor_ticks'])) for r in csv.DictReader(f,delimiter='\t')}
with (M/'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv').open() as f:
    fixed={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(f,delimiter='\t') if r['address_form']=='0'}
FMT={'word':'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o',
     'control':'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d',
     'byte':'%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o',
     'muldiv':'%d %03o %d %d %06o %06o %d %012o %012o %012o %012o %012o %012o'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir()
    dep=load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json',V['ANCHORS']['PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'])
    prior=load(M/'PDP6-GCC-PHASE-G-REMAINING-POLICY-20261209-V575.json','b6d00cee62410374da1028f8aec4e1c1bb196595a03941415c498c57c6fd2a83')
    delta_path=Path('/home/theseus/tmp/gcc-phase-h-production-v603.D9Y6qRZF/runtime-form-v608/report.json')
    require(sha(delta_path)=='a650762cc99dd2fbccdeee9e40daf9d15b9766f0e4c33b15dd885aa29fe0231d','V608 identity')
    delta=json.loads(delta_path.read_text())
    for n,h in dep['installed_files'].items():
        if 'p10stdio' not in n and not n.endswith(('/cc1','/collect2','/tradcpp0','/pdp10-dec-none-gcc')):
            require(sha(a.prefix/n)==h,'installation '+n)
    require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')=='59c5c2e4ffe30c43a4fc443a824d2e84c60e5cdcf58d287f2ce31b27029a58dc','production compiler')
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'probe source '+n)
    for n,h in prior['policy_manifests'].items():require(sha(M/n)==h,'policy '+n)
    forms={tuple(f) for f in delta['unjoined']};require(len(forms)==4,'extent')
    sites=defaultdict(set)
    for row in delta['rows']:
        name=row['archive']; raw=name.startswith('raw72/'); version=name[-3]; d=delta_path.parent/(("raw72" if raw else "native71")+'-'+version)
        require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/name)==row['archive_sha256'],'archive identity')
        require(sha(d/'trace.dobj')==row['object_sha256'] and sha(d/'trace.log')==row['trace_sha256'],'trace identity')
        o=O['object_data'](O['words'](d/'trace.dobj'));k,_=T['trace'](d/'trace.log',o['text']+o['data'])
        rel={off:(typ,target,sym,add) for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        for i,(w,t) in enumerate(zip(o['text'],k)):
            f=F['form'](w,i in rel,False)
            if t!='I' or f not in forms:continue
            require(i not in rel,'unexpected relocation')
            sites[f].add((w,None))
    require(set(sites)==forms,'all residual forms present')
    checks={'word':W['compare'],'control':C['check'],'byte':B['check'],'muldiv':D['check']}
    rows=[]
    for i,(f,words) in enumerate(sorted(sites.items())):
        d=a.work/('form-%02d'%i);d.mkdir()
        r=dict(form=list(f),words=[dict(word='%012o'%w,literal=None if lit is None else '%012o'%lit) for w,lit in sorted(words)],status='FAIL')
        vectors=[];expected={}
        op=int(f[0],8);ac,x=f[1],f[3]
        family='byte' if op==0o135 else 'muldiv' if op==0o235 else 'control' if 0o300<=op<=0o377 else 'word'
        def add(vec,taken,ticks):
            k=len(vectors);vectors.append((k,)+tuple(vec))
            expected[k]=(op,int(taken),ticks) if family in ('word','control') else (op,ticks)
        try:
            for w,lit in sorted(words):
                y=w&HALF
                if family=='byte':
                    require(y==4 and not x,'LDB exact pointer')
                    for s in (1,6,9,16,18,35,36):
                        for pos in sorted({0,(36-s)//2,36-s}):
                            for target in (0,3,y,ac,0o1500,0o37777):
                                for value in (0,WORD,0o123456701234):
                                    for ix in (0,5):
                                        bp=(pos<<30)|(s<<24)|(ix<<18)|((target-bool(ix))&HALF)
                                        v=(0,op,ac,0,y,y,target,ix,0,bp,value,bp if target==y else value,0)
                                        add(v[1:],0,B['predict'](v,int(bool(ix)),components,EA))
                elif family=='muldiv':
                    require(y==10 and not x,'DIVI immediate 10')
                    for q in (0,1,-1,17,-17,131071,-131071,(1<<30)-1,1-(1<<30)):
                        for mag in (0,1,9):
                            rem=mag*(-1 if q<0 else 1);h,l=D['pair'](q*y+rem)
                            oq,orr,t=D['division'](h,l,y,True,EA['transfer'].carry_extra)
                            require((oq,orr)==(q&WORD,rem&WORD),'division oracle')
                            base=fixed[op,'immediate']
                            add((op,ac,0,y,y,base,h,l,y,0,oq,orr),0,base+t)
                else:
                    for final_y in ((0o1200,0o2000,0o37777) if lit is not None else (y,)):
                        z=dict(opcode=f[0],ac=ac,index=x,y=final_y,operand_role='word-operand')
                        for vec in V['vectors'](z,W['VALUES'],W['immediate']):
                            _,_,_,_,yy,ea,_,av,bv,ix=vec
                            if lit is not None:
                                bv=lit;vec=vec[:8]+(bv,ix)
                            steps=[(yy,ix if x else None,False)]
                            if family=='control':
                                taken,t=C['prediction'](WM,op,ac,av,bv,steps,0)
                                add(vec+(0,),taken,t)
                            else:add(vec,0,WM['word_ticks'](op,ac,av,bv,steps))
            require(vectors,'no vectors')
            exe=Path(prior['work'])/(family+'-probe-v575')
            require(sha(exe)==prior['probe_sha256'][family],'probe identity')
            with (d/'vectors.txt').open('x') as out:
                for v in vectors:out.write(FMT[family]%v+'\n')
            with (d/'vectors.txt').open('rb') as inp,(d/'samples.tsv').open('xb') as out,(d/'probe.log').open('xb') as err:
                proc=subprocess.run([exe],stdin=inp,stdout=out,stderr=err,timeout=60)
            with (d/'samples.tsv').open() as inp:samples=list(csv.DictReader(inp,delimiter='\t'))
            r.update(samples=len(samples),generated=len(vectors),returncode=proc.returncode,vectors_sha256=sha(d/'vectors.txt'),samples_sha256=sha(d/'samples.tsv'),probe_log_sha256=sha(d/'probe.log'))
            require(proc.returncode==0,'probe '+(d/'probe.log').read_text()[-500:])
            checks[family](samples,expected)
            r['status']='BOUNDED_POLICY_PASS'
        except Exception as e:r['error']=str(e)
        rows.append(r);print(f,r['status'],r.get('samples'),r.get('error',''),flush=True)
    report=dict(schema='gcc-pdp6-phase-h-runtime-policy-v609',compiler_sha256=sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'),parent_sha256=sha(delta_path),work=str(a.work),script_sha256=sha(__file__),forms=rows,counts=dict(Counter(r['status'] for r in rows)),scope='Four V608 missing form joins, actual encoded operands and selected final linked literal role, successful division, bounded EA/byte classes. No unconditional timing for unknown runtime state.',source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(report['counts'],sum(r.get('samples',0) for r in rows),flush=True)

if __name__=='__main__':main()
