#!/usr/bin/env python3
"""Bind the 62 current register-field templates to existing cost policies.

Use exact V558 emitted sequences and the existing V345 assembler observer.
Verify P/S/I/X/Y and actual accumulator aliases; a byte-pointer literal is
core data, not a second instruction. No new timing or guest matrix.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import os

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
OP={'ldb':0o135,'dpb':0o137,'hlrz':0o554,'hlre':0o574,'hrl':0o504,'lsh':0o242,'ash':0o240}
HALF=(1<<18)-1

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve();d=w/'field-v560';d.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-DYNAMIC-FAMILY-REBIND-20261209-V557.json','3c24793519f54c7f63650ceedea9506a318c70160f45d0e81372a8a780a27c0f')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    byte=read(M/'PDP6-GCC-BYTE-PRICE-20261206-V212A.json','a843df763dbf6873804fc803bac2f952186e0b570aaf88af7adb4d4428807932')
    shift=read(M/'PDP6-GCC-SHIFT-PRICE-20261206-V211.json','c3d45b90a93fb352e760126196ddd6f18392b2eacdd1f7ae1b0d749bfb6bdedb')
    subreg=[read(M/n,h) for n,h in (('PDP6-GCC-SUBREG-SPILL-BOUNDED-20261207-V266.json','ff2b2a39681e1237c492ce3f0fb105ef820895dda6f6feba4d7a5959130fe729'),('PDP6-GCC-SUBREG-REPAIR-BOUNDED-20261207-V265.json','f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15'))]
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    a=read(w/'index-v559.json','02b9d628682d12db7158de5767f719e712e4c9f57eb3518653ca341a049b9255')
    replay=read(w/'static-v558.json','2e64405c1d713a016c8d4457fb0fd799b068f3d29ff018fa76b2b367b8398282')
    paths={r['code']:r for r in a['static_paths'] if r['current_static_disposition']=='bounded_current_observation' and r['code']>=434 and not r.get('v531_static_cost_contract')}
    require(len(paths)==62,'field path extent')
    refs=defaultdict(list);lines=[];expected=[]
    for r in replay['rows']:
        if r['domain']!='focused':continue
        q=w/'static-v558'/r['domain']/r['family']/r['profile']
        require(sha(q/'gdb.log')==r['log_sha256'],'focused log')
        for l in (q/'gdb.log').read_text().splitlines():
            if not l.startswith('CASE '):continue
            i,c,alt=map(int,l.split()[1:])
            if c not in paths:continue
            require(alt==0,'field alternative')
            f=q/('seq-%03d.s'%i);require(sha(f)==r['sequence_sha256'][f.name],'sequence')
            group=[]
            for l in f.read_text().splitlines():
                l=l.strip()
                if not l:continue
                m=re.fullmatch(r'(ldb|dpb) ([0-7]+),\[POINT 9,([0-7]+),(8|17|26)\]',l)
                if m:
                    name,ac,reg,right=m.groups();ac=int(ac,8);reg=int(reg,8);pos=35-int(right)
                    require(ac<16 and reg<16 and pos in (9,18,27),'byte domain')
                    z=dict(opcode=OP[name],ac=ac,reg=reg,pointer=(pos<<30)|(9<<24)|reg,policy=['BYTE','RELOCATION'],inner_alias=ac==reg,ea='relocated core literal; direct fast accumulator data',position=pos,size=9)
                else:
                    m=re.fullmatch(r'(hlrz|hlre|hrl|lsh|ash) ([0-7]+),(-?[0-7]+)',l)
                    require(m is not None,'unexpected field sequence '+l)
                    name,ac,y=m.groups();ac=int(ac,8);y=int(y,8)
                    require(ac<16,'ac')
                    if name in ('lsh','ash'):
                        require(y in (-0o33,0o33),'shift domain')
                        z=dict(opcode=OP[name],ac=ac,y=y&HALF,policy=['SHIFT'],ea='immediate signed nine-bit count',count=y)
                    else:
                        require(0<=y<16,'register source')
                        z=dict(opcode=OP[name],ac=ac,y=y,policy=['alias' if ac==y else 'fixed'],ea='direct fast accumulator operand',operand_alias=ac==y)
                z['offset']=len(expected);expected.append(z);group.append(z);lines.append(' '+l)
            refs[c].append(dict(profile=r['profile'],family=r['family'],index=i,sequence_sha256=sha(f),instructions=group))
    require(set(refs)==set(paths) and all(len(v)==20 for v in refs.values()),'field contexts')
    # Reuse the qualified DAS provenance observer and object parser.
    V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-form-delta-v508.py'));O,F,T=V['O'],V['F'],V['T']
    rt=read(M/'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085')
    trace=Path(rt['work'])/'audit/das-trace-v345';require(sha(trace)==rt['trace_binary_sha256'],'trace binary')
    src=d/'fields.s';src.write_text('.text\n'+'\n'.join(lines)+'\n')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for binary,name in ((p/'bin/das','ordinary'),(trace,'trace')):
        with (d/(name+'.log')).open('xb') as log:subprocess.run([binary,'-c','-o',d/(name+'.dobj'),src],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    require(sha(d/'ordinary.dobj')==sha(d/'trace.dobj'),'trace object')
    obj=O['object_data'](O['words'](d/'ordinary.dobj'));kinds,_=T['trace'](d/'trace.log',obj['text']+obj['data'])
    require(kinds[:len(expected)]==['I']*len(expected) and all(k=='L' for k in kinds[len(expected):]),'instruction/literal provenance')
    rels={off:(typ,target,sym,add) for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
    known={tuple(x['form']):x for x in ledger['forms']}
    stats=Counter();forms=Counter();unmatched=Counter()
    for z in expected:
        i=z['offset'];x=obj['text'][i];op,ac=z['opcode'],z['ac']
        require(x>>27==op and (x>>23)&15==ac and ((x>>18)&31)==0,'encoded opcode/ac/i/x')
        if 'pointer' in z:
            typ,target,sym,add=rels.pop(i);require((typ,target,sym)==(1,1,0) and x&HALF==0,'literal relocation')
            require(len(expected)<=add<len(obj['text']) and obj['text'][add]==z['pointer'],'pointer selector')
            f=F['form'](x|0o1200,True,True)
            z['literal_offset']=add
        else:
            require(i not in rels and x&HALF==z['y'],'encoded operand')
            f=F['form'](x,False,True)
        z['word']='%012o'%x;z['form']=list(f);forms[f]+=1
        for pol in z['policy']:require(pol in ledger['policies'],'policy')
        # A normalized match is supporting evidence, not a whole
        # instruction timing claim. Shared BYTE/SHIFT/fixed/alias
        # policies are conditioned on the exact decoded operand domain.
        k=known.get(f)
        if k:z['ledger_policy']=k['policy'];stats['ledger-form']+=1
        else:unmatched[f]+=1;stats['shared-domain']+=1
        stats.update(z['policy'])
    require(not rels,'unbound relocation')
    for c,rs in refs.items():
        r=paths[c]
        r['v531_static_cost_contract']=dict(kind='register-field-shared-policy',contexts=rs,policy_ids=sorted({p for x in rs for z in x['instructions'] for p in z['policy']}),scope='Direct physical fast-AC operands or relocated core pointer literal with direct fast-AC inner address. BYTE valid width/position formula, SHIFT signed count and fixed/alias word policies; exact timing is not inferred beyond admitted model classes. Literal pool occupancy is separate from inline length.')
    a.update(schema='gcc-pdp6-register-field-policy-v560',field_cost_policy_paths=62,field_cost_policy_contexts=1240,field_encoded_instruction_instances=len(expected),field_literal_words=len(obj['text'])-len(expected),field_cost_policy_counts=dict(stats),field_form_counts=[[list(f),n] for f,n in sorted(forms.items())],field_shared_domain_forms=[[list(f),n] for f,n in sorted(unmatched.items())],field_object_sha256=sha(d/'ordinary.dobj'),field_trace_sha256=sha(d/'trace.log'),field_source_sha256=sha(src),static_unjoined_template_paths=13,script_sha256=sha(__file__),qualification_complete=False,release_ready=False,full_context_complete=False)
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 62 field paths,1240 contexts',len(expected),'instruction words',len(obj['text'])-len(expected),'literal words',dict(stats),'shared-domain forms',len(unmatched),flush=True)
if __name__=='__main__':main()
