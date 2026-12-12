#!/usr/bin/env python3
"""Bind the 13 remaining static templates using existing V217 policies.

Retain exact V558/V560 evidence. Decode actual assembled instruction
words and relocation entries, separating inline length from pool words.
No new timing oracle or broad guest replay.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import os
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-register-field-policy-v560.py'))
sha,read,require=V['sha'],V['read'],V['require']
H=(1<<18)-1
MASK=(1<<36)-1
OP={'div':0o234,'ash':0o240,'lsh':0o242,'move':0o200,'setz':0o400,
    'jfcl':0o255,'jcry0':0o255,'add':0o270,'tdza':0o634,
    'movei':0o201,'andi':0o405,'ldb':0o135}
ALLOWED={'exact-template-and-constraint-rebind','exact-template-current-narrowed-constraint','register-field-shared-policy'}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w,b=arg.prefix.resolve(),arg.work.resolve(),arg.prior.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    anchors={'PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json':'dec8fb1393607b98e5412d02bdbc58766ba18177709de282c4c8b685738944fe',
             'PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json':'2aeb1e720f256b39c3b801b5a7629e8896d14e3383f332e8cb36f5bcade2e629',
             'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json':'44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548',
             'PDP6-GCC-SUBREG-REPAIR-BOUNDED-20261207-V265.json':'f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15'}
    evidence={n:read(M/n,h) for n,h in anchors.items()}
    require(evidence[next(iter(anchors))]['div_literal_intervals']==252,'DIV model extent')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    a=read(b/'index-v560.json',dep['reports']['index-v560']['sha256'])
    replay=read(b/'static-v558.json',dep['reports']['static-v558']['sha256'])
    paths={(r['code'],r['current_alternative']):r for r in a['static_paths'] if r['current_alternative'] is not None}
    todo={k:r for k,r in paths.items() if r['current_static_disposition']=='bounded_current_observation' and r.get('v531_static_cost_contract',{}).get('kind') not in ALLOWED}
    require(len(todo)==13 and {r['current_id'] for r in todo.values()}=={r['id'] for r in dep['remaining_template_contracts']},'tail extent')
    T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-form-delta-v508.py'));O,F,A=T['O'],T['F'],T['T']
    rt=read(M/'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085')
    trace=Path(rt['work'])/'audit/das-trace-v345';require(sha(trace)==rt['trace_binary_sha256'],'trace binary')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    refs=defaultdict(list);stats=Counter();forms=Counter();unmatched=Counter();profile_rows=[]
    known={tuple(x['form']):x for x in ledger['forms']}
    for r in replay['rows']:
        domain,family,profile=(r[k] for k in ('domain','family','profile'))
        if not (domain in ('focused','tail') or family in ('logic','count')):continue
        d=b/'static-v558'/domain/family/profile
        require(sha(d/'gdb.log')==r['log_sha256'],'probe log')
        marks=[]
        for l in (d/'gdb.log').read_text().splitlines():
            z=l.split()
            if not z or z[0] not in ('CASE','PRINT'):continue
            if family=='carry' and z[3]=='0':continue
            marks.append((int(z[1]),int(z[2]),int(z[4] if family=='carry' else z[3])))
        selected=[(i,c,alt) for i,c,alt in marks if (c,alt) in todo]
        if not selected:continue
        q=w/domain/family/profile;q.mkdir(parents=True)
        if domain=='focused':
            lines=[];slices=[]
            for i,c,alt in selected:
                f=d/('seq-%03d.s'%i);require(sha(f)==r['sequence_sha256'][f.name],'focused sequence')
                seq=[l.strip() for l in f.read_text().splitlines() if l.strip()]
                slices.append((i,c,alt,len(lines),seq));lines.extend(seq)
            source=q/'wrapped.s';source.write_text('.text\n'+'\n'.join(lines)+'\n')
        else:
            require(sha(d/'printer.s')==r['printer_sha256'],'printer')
            lines=[l.strip() for l in (d/'printer.s').read_text().splitlines() if l.strip()]
            off=0;slices=[]
            for i,c,alt in marks:
                t=paths[c,alt]['current_static_contract']['template']
                n=0 if t in ('','%; nothing','#') else len(t.split(chr(92)+';'))
                if (c,alt) in todo:slices.append((i,c,alt,off,lines[off:off+n]))
                off+=n
            require(off==len(lines),'complete printer boundary')
            source=d/'wrapped.s'
        for exe,name in ((p/'bin/das','ordinary'),(trace,'trace')):
            with (q/(name+'.log')).open('xb') as log:subprocess.run([exe,'-c','-o',q/(name+'.dobj'),source],cwd=q,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        require(sha(q/'ordinary.dobj')==sha(q/'trace.dobj'),'trace object')
        if domain!='focused':require(sha(q/'ordinary.dobj')==r['object_sha256'],'replay object')
        obj=O['object_data'](O['words'](q/'ordinary.dobj'));kinds,_=A['trace'](q/'trace.log',obj['text']+obj['data'])
        require(kinds[:len(lines)]==['I']*len(lines),'printer instruction extent')
        rel={off:(typ,target,sym,add) for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
        for i,c,alt,start,seq in slices:
            t=todo[c,alt]['current_static_contract']['template']
            templates=t.split(chr(92)+';')
            require(len(templates)==len(seq),'template length')
            ins=[]
            for j,(tmpl,l) in enumerate(zip(templates,seq)):
                name,operand=l.split(None,1);require(name==tmpl.split()[0].replace('%_',''),'template opcode '+l)
                x=obj['text'][start+j];op,ac,ind,ix,y=x>>27,(x>>23)&15,(x>>22)&1,(x>>18)&15,x&H
                require(op==OP[name],'encoded opcode '+l)
                rloc=rel.get(start+j)
                z=dict(text=l,word='%012o'%x,opcode='%03o'%op,ac=ac,indirect=ind,index=ix,y=y,relocation=rloc)
                if name in ('jfcl','jcry0'):
                    expected_ac=0o17 if name=='jfcl' else 4
                    require(ac==expected_ac and not ind and not ix and rloc is not None,'carry control encoding')
                    require(tuple(rloc[:3])==(1,1,0) and rloc[3]==start+j+(1 if name=='jfcl' else 2),'carry branch target')
                    z.update(policy=['CONTROL','RELOCATION'],ea='local branch target; carry flags and both successors')
                else:
                    s,e=operand.split(',',1);require(int(s,8)==ac,'AC')
                    if name in ('div','ldb'):
                        require(not ind and not ix and rloc is not None and tuple(rloc[:3])==(1,1,0) and y==0,'literal relocation')
                        k=rloc[3];require(kinds[k]=='L','literal provenance')
                        if name=='div':
                            divisor=int(e[1:-1],8)
                            require(divisor and obj['text'][k]==divisor&MASK and ac<15,'DIV literal value/pair')
                            z.update(policy=['MULDIV','RELOCATION'],ea='relocated core signed nonzero divisor',divisor=divisor,scope='successful signed division; exceptional timing excluded')
                        else:
                            m=re.fullmatch(r'\[POINT 9,([0-7]+),8\]',e);require(m is not None,'field literal')
                            inner=int(m[1],8);require(inner<16 and obj['text'][k]==(27<<30)|(9<<24)|inner,'field pointer')
                            z.update(policy=['BYTE','RELOCATION'],ea='relocated core pointer; direct fast AC',inner_ac=inner,inner_alias=inner==ac)
                    else:
                        m=re.fullmatch(r'(@?)([-+]?[0-7]*)(?:\(([0-7]+)\))?',e);require(m is not None,'operand syntax '+l)
                        yi=int(m[2] or '0',8)&H;xi=int(m[3] or '0',8)
                        require(ind==bool(m[1]) and ix==xi and y==yi and not rloc,'encoded operand '+l)
                        if name in ('ash','lsh'):
                            require(not ind and not ix,'shift addressing')
                            count=y&511;count=count-512 if count&256 else count
                            z.update(policy=['SHIFT'],ea='signed nine-bit immediate shift count',count=count)
                        elif name in ('movei','andi','setz'):
                            require(not ind and not ix,'immediate/fixed addressing')
                            z.update(policy=['fixed'],ea='immediate value or ignored E; no data fetch')
                        elif ix or ind:
                            z.update(policy=['ADDRESS'],ea='indexed or indirect; actual resolved EA/alias conditional')
                        else:z.update(policy=['alias' if ac==y else 'fixed'],ea='direct fast AC' if y<16 else 'direct core operand',operand_alias=y==ac)
                        if name=='tdza':
                            require(not ind and not ix and y==ac,'carry zero/skip')
                            z['policy'].append('CONTROL')
                for pol in z['policy']:require(pol in ledger['policies'],'policy')
                f=F['form'](x,bool(rloc),False);z['form']=list(f);forms[f]+=1
                if f in known:stats['ledger-form']+=1
                else:unmatched[f]+=1;stats['shared-domain']+=1
                stats.update(z['policy']);ins.append(z)
            refs[c,alt].append(dict(profile=profile,domain=domain,family=family,index=i,inline_words=len(seq),instructions=ins))
        profile_rows.append(dict(profile=profile,domain=domain,family=family,object_sha256=sha(q/'ordinary.dobj'),trace_sha256=sha(q/'trace.log'),contexts=len(slices)))
    require(set(refs)==set(todo),'unbound tail paths')
    for key,rs in refs.items():
        r=todo[key]
        require(len(rs)==sum(x['observations'] for x in r['v531_static_binding']['profiles']),'context extent '+r['current_id'])
        r['v531_static_cost_contract']=dict(kind='static-tail-shared-policy',contexts=rs,policy_ids=sorted({p for x in rs for z in x['instructions'] for p in z['policy']}),scope='Actual encoded operands and source guard/constraint contract; relocation, index, successful arithmetic and control paths remain conditional. Existing bounded policies only; not a new exact timing claim.')
    a.update(schema='gcc-pdp6-static-policy-tail-v564',static_unjoined_template_paths=0,static_template_contracts_complete=True,static_tail_paths=13,static_tail_contexts=sum(map(len,refs.values())),static_tail_instruction_instances=sum(forms.values()),static_tail_policy_counts=dict(stats),static_tail_shared_domain_forms=[[list(f),n] for f,n in sorted(unmatched.items())],static_tail_profiles=profile_rows,static_tail_evidence=anchors,qualification_complete=False,release_ready=False,full_context_complete=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 13 paths',a['static_tail_contexts'],'contexts',sum(forms.values()),'instructions',dict(stats),flush=True)
if __name__=='__main__':main()
