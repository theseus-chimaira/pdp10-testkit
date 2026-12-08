#!/usr/bin/env python3
"""Bind only the newly executed constant, natural-scope and SUBREG checks."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-constant-v264.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-loadhi-context-v263.py'))
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-strict-retained-v264.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,O,guest=T['C'],T['O'],T['guest']
ANCHOR='8de5314f9be060ad7d1711dd98cc21ae1b040237b897ad15eb313e13df93759a'
REPORTS={
 'constant-v264':'test-gcc-pdp6-loadhi-constant-v264.py',
 'natural-scope-v264':'audit-gcc-pdp6-loadhi-natural-scope-v264.py',
 'subreg-fields-v264':'test-gcc-pdp6-halfword-loop-collect-v262.py',
 'subreg-trace-v264':'audit-gcc-pdp6-subreg-producer-v264.py',
 'subreg-trace-r2-v264':'audit-gcc-pdp6-subreg-producer-r2-v264.py',
 'subreg-strict-v264':'test-gcc-pdp6-subreg-strict-v264.py',
 'subreg-strict-retained-v264':'test-gcc-pdp6-subreg-strict-retained-v264.py'}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    parent=M/'PDP6-GCC-LOADHI-BOUNDED-REVIEW-20261207-V263.json'
    require(sha(parent)==ANCHOR and sha(T['PARENT'])==T['ANCHOR'],'parent anchors')
    p=load(T['PARENT']);prev=load(parent)
    old=load(w/'partial-v262.json');prefix=Path(prev['candidate_prefix']);cc=prefix/T['LIB'];lib=cc.parent
    require(sha(cc)==prev['cc1_sha256']==T['CC'] and sha(w/'build-r3-v262/gcc/cc1')==T['CC'],'candidate compiler')
    require(sha(ROOT.parent/old['changed_source'])==prev['candidate_source_sha256'] and sha(w/'before-v262-pdp10.c')==p['source_sha256'][old['changed_source']],'source identity')
    for n,h in p['generated'].items():require(sha(w/'build-r3-v262/gcc'/n)==h,'generated '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    rr={};scripts={}
    for n,s in REPORTS.items():
        r=load(w/(n+'.json'));f=ROOT/'tools'/s
        require(r['cc1_sha256']==T['CC'] and r['parent_sha256']==T['ANCHOR'] and r['script_sha256']==sha(f),'report identity '+n)
        require(not r['source_complete'] and not r['deployment_ready'],'report scope')
        rr[n]=r;scripts['tools/'+s]=sha(f)
    def files(d,r,pairs):
        for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))
    def replay(d,r,objs,archives,want):
        addr,link=C['replay'](objs,archives,d,(),False)
        require(all(r[k]==v for k,v in link.items()),'link replay '+str(d))
        logs=guest(None,d,addr,None,want,True)
        require(all(r[k]==v for k,v in logs.items()),'guest logs')
    def arcs(bits,arch):
        raw='raw72/' if int(bits)==72 else ''
        names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        return {n:O['archive'](lib/n) for n in names}
    # Exhaust the 16-bit value domain for the sentinel recurrence.
    # This proves the arithmetic loop, not the physical byte-pointer
    # access ordering, which is independently observed below.
    for value in range(65536):
        accum=(1<<20)|(value>>15)
        for k in range(14,-1,-1):
            require(accum < (1<<35),'early sentinel')
            accum=(accum<<1)|((value>>k)&1)
        require(accum==(1<<35)|value and accum&((1<<35)-1)==value,'sentinel result')
    const=rr['constant-v264'];rows=T['cases']()
    require(const['rows']==rows and len(rows)==432 and const['planned_guests']==const['completed_guests']==444 and not const['errors'],'constant domain')
    profiles={r['profile']:r for r in const['profiles']};require(set(profiles)=={'base-71','base-72','pdp6-71','pdp6-72'},'profile domain')
    for name,r in profiles.items():
        arch,bits=name.split('-');d=w/'constant-v264'/name
        files(d,r,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
        require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and r['accepted']==432 and not r['rejects'],'constant strict source')
        require(sha(d/'seed.s')==sha(d/'plain.s'),'seed identity')
        for k,h in r['sequences'].items():
            c=rows[int(k)];f=d/('seq-%03d.s'%int(k));text=f.read_text()
            require(sha(f)==h,'constant sequence')
            require(text.count('[POINT 1,bitdata,%d]'%c['start'])==1 and 'tlne' not in text and 'tlnn' not in text and 'BPN' not in text,'constant path')
    seen=set()
    for r in const['guests']:
        name=r['profile'];i=r['row'];c=rows[i];d=w/'constant-v264'/r['cell'];neg=r['negative']
        require(r['status']=='pass' and r['request_ok'] and not r['request_mismatches'],'constant outcome')
        require(name.startswith('pdp6') and c['vol']==1 and (not neg or c['start']==0),'guest domain')
        key=(name,i,neg);require(key not in seen,'duplicate guest');seen.add(key)
        group=list(T['vectors'](c));group=group[:1] if neg else group
        seq=(w/'constant-v264'/name/('seq-%03d.s'%i)).read_text()
        require((d/'oracle.s').read_text()=='.equ bitdata,030000\n'+T['harness'](seq,group,neg),'constant oracle')
        files(d,r,[('oracle.s','source_sha256'),('watch.log','watch_sha256')])
        objs=[d/('%d.dobj'%j) for j in range(2)]
        require([sha(f) for f in objs]==r['objects'],'constant objects')
        replay(d,r,objs,{},(1,1) if neg else (0,0))
        require(A['decode'](d/'watch.log',group,neg)==[q['want'] for q in group] and r['checks']==r['intervals']==len(group),'constant accesses')
    require(seen=={(name,i,neg) for name in ('pdp6-71','pdp6-72') for i,c in enumerate(rows) if c['vol'] for neg in ((False,True) if c['start']==0 else (False,))},'constant exact guest domain')
    pos=2*sum(r['checks'] for r in const['guests'] if not r['negative'])
    neg=2*sum(r['negative'] for r in const['guests'])
    intervals=sum(r['checks'] for r in const['guests'])
    require((pos,neg,intervals)==(5184,24,2604),'constant counts')
    print('PASS constant',pos,intervals,flush=True)
    nat=rr['natural-scope-v264'];nrows={r['cell']:r for r in nat['rows']}
    require(len(nrows)==88 and nat['selected_count']==88 and nat['excluded_count']==836 and nat['changed']==80 and nat['identical']==8 and not nat['errors'],'natural extent')
    af=M/'PDP6-GCC-ANNOTATED-REBIND-20261207-V261.json';nf=M/'PDP6-GCC-NARROW-NATURAL-20261207-V260.json'
    require(sha(af)==nat['old_annotation_sha256']==p['manifests'][af.name] and sha(nf)==nat['old_natural_sha256']==p['manifest_sha256'][nf.name],'old corpus binding')
    base=Path(p['private_prefix']).parent/'natural-v260';aw=Path(p['private_work'])/'annotated-v261';oldnat={r['cell']:r for r in load(nf)['rows']}
    selection=set();stream_count=0
    for r in load(af)['rows']:
        name=r['cell'];f=aw/name/'oracle.s';require(sha(f)==r['assembly_sha256'],'old annotations')
        text=f.read_text();hit=bool(re.search(r'\b(?:loadhi|zloadhi|sloadhi_1|sloadhi_2|storehi)\b|%LBP[NDP]',text))
        stream=bool(re.search(r'^\s*ldb [01],0\(017\)',text,re.M|re.I));require(not stream or hit,'missed old stream')
        stream_count+=stream
        if hit:selection.add(name)
    require(selection==set(nrows) and set(nat['excluded'])==set(oldnat)-selection and stream_count==80,'exact selection')
    savings=[]
    for name,r in nrows.items():
        d=w/'natural-scope-v264'/name;oldrow=oldnat[name];b=base/name
        files(d,r,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')])
        files(b,oldrow,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')])
        require(r['source_sha256']==oldrow['source_sha256'] and r['old_assembly_sha256']==oldrow['assembly_sha256'],'source binding')
        cmd=load(b/'command.json');cmd[0]=str(cc);require(load(d/'command.json')==cmd,'exact compile command')
        require(r['identical']==(r['assembly_sha256']==r['old_assembly_sha256']),'assembly identity')
        if r['identical']:continue
        files(d,r,[('oracle.dobj','object_sha256'),('old.dobj','old_object_sha256')])
        for file,key in (('oracle.dobj','new_size'),('old.dobj','old_size')):
            obj=O['object_data'](O['words'](d/file));require([len(obj['text']),len(obj['data']),obj['bss']]==r[key],'object size')
        require(r['old_size'][1:]==r['new_size'][1:],'data/bss change')
        savings.append(r['old_size'][0]-r['new_size'][0])
        _,_,bits,arch,_,_=name.split('-',5)
        replay(d,r,[w/'natural-scope-v264/crt.dobj',d/'oracle.dobj',w/'natural-scope-v264/abort.dobj'],arcs(bits,arch),(0,0))
    require((len(savings),min(savings),max(savings),sum(savings))==(80,57,472,12704),'savings')
    print('PASS natural scope',len(savings),flush=True)
    natural=rr['subreg-fields-v264'];trace=rr['subreg-trace-r2-v264']
    require(natural['completed_cells']==16 and natural['guest_runs']==32 and not natural['errors'] and not natural['wrong_result_cells'],'natural SUBREG')
    require(sha(ROOT/'tests/semantic/regression/gcc-pdp6-subreg-fields-v264.c')==natural['fixture_sha256'],'fixture')
    require(trace['natural_sha256']==sha(w/'subreg-fields-v264.json') and len(trace['rows'])==16 and not trace['errors'],'trace domain')
    nr={r['cell']:r for r in natural['rows']};counts=Counter()
    for r in trace['rows']:
        q=nr[r['cell']];d=w/'subreg-fields-v264'/r['cell'];u=w/'subreg-trace-r2-v264'/r['cell']
        files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
        replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),(0,0))
        files(u,r,[('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
        require(r['assembly_sha256']==q['assembly_sha256'] and not r['high'],'trace evidence')
        for tag,mode,byte,n in r['counts']:
            require(mode in ('HI','QI') and int(byte)==(2 if mode=='HI' else 3),'non-lowpart observed')
            counts[tag,mode,int(byte)]+=int(n)
    require(sum(v for k,v in counts.items() if k[0]=='SIMPLIFY')==472 and sum(v for k,v in counts.items() if k[0]=='HARD')==188,'trace counts')
    strict=rr['subreg-strict-retained-v264']
    require(strict['rows']==S['cases']() and strict['completed_guests']==strict['planned_guests']==40 and strict['synthetic_wrong_result_cells']==16 and not strict['errors'],'strict domain')
    require(rr['subreg-strict-v264']['completed_guests']==0 and len(rr['subreg-strict-v264']['errors'])==4,'initial diagnostic')
    for r in strict['profiles']:
        d=w/'subreg-strict-v264'/r['profile'];files(d,r,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
        require(r['accepted']==12 and r['simplify']==[[str(i),'REG',str(c['b'])] for i,c in enumerate(strict['rows'])],'strict simplification')
        for i,h in r['sequences'].items():
            f=d/('seq-%03d.s'%int(i));require(sha(f)==h,'strict sequence')
    for r in strict['guests']:
        d=w/'subreg-strict-retained-v264'/r['cell'];i=r['row'];c=strict['rows'][i]
        seq=(w/'subreg-strict-v264'/r['profile']/('seq-%03d.s'%i)).read_text()
        text,expected,actual=S['harness'](c,seq,r['logical'])
        require((d/'oracle.s').read_text()==text and expected==r['logical_value'] and actual==r['physical_value'],'strict oracle')
        files(d,r,[('oracle.s','source_sha256')])
        objs=[d/('%d.dobj'%j) for j in range(2)];require([sha(f) for f in objs]==r['objects'],'strict objects')
        replay(d,r,objs,{},(1,1) if r['logical'] and expected!=actual else (0,0))
    print('PASS natural and synthetic SUBREG diagnostics',flush=True)
    result=dict(schema='gcc-pdp6-loadhi-subreg-review-v264',parent_sha256=ANCHOR,
                qualified_parent_sha256=T['ANCHOR'],cc1_sha256=T['CC'],qualified_compiler_sha256=p['cc1_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),scripts_sha256=scripts,
                report_sha256={n+'.json':sha(w/(n+'.json')) for n in REPORTS},
                constant_strict_cases=1728,constant_guest_runs=888,constant_positive_checks=pos,
                constant_negative_guest_runs=neg,constant_intervals=intervals,sentinel_values=65536,
                natural_selected=88,natural_identical=8,natural_changed=80,natural_not_recompiled=836,
                natural_guest_runs=160,root_text_savings_range=[57,472],natural_subreg_guest_runs=32,
                subreg_trace_counts=[list(k)+[v] for k,v in sorted(counts.items())],
                strict_subreg_cases=48,strict_subreg_guest_runs=80,synthetic_wrong_result_guest_runs=32,
                movhi_subreg_producer_pending=True,dependency_scoped_rebind_pending=True,
                constant_logical_pointer_pending=False,new_semantic_closures=0,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v264 review; 836 historical cells not recompiled')
if __name__=='__main__':main()
