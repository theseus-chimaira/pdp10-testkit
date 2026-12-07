#!/usr/bin/env python3
"""Rebase G2's current MD inventory and index static opcode evidence.

This is a producer inventory, not an exact form or reachability proof.
Keep literal data distinct from executable words. Historical sample
references indicate opcode coverage only until operand domains are joined.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
E=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-emission-v123.py'))
PARENT=M/'PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V229.json'
OLD=M/'PDP6-GCC-MD-INVENTORY-20261206-V196A.json'
POINTS={'POINT 6,%0,11','POINT 6,%0,5','POINT 6,(17),5'}
NARROW={'floatunsqisf2':('0777',False),'floatunshisf2':('0777777',False),'floatunsqidf2':('0777',True),'floatunshidf2':('0777777',True)}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def describe(t,r,table):
    # The four signed ADJBP alternatives already reviewed in v127/v128
    # contain these exact three POINT 6 literals. Validate each statement
    # separately and preserve its original text, printers and family ID.
    seq=[]
    for stmt in E['statements'](t):
        special=[p for p in re.findall(r'\[([^\[\]]*)\]',stmt) if p in POINTS or p=='0']
        if not special:seq.extend(E['describe'](stmt,r,table));continue
        require(len(special)==1,'literal payload domain');payload=special[0]
        if payload=='0':require(r['name'] in NARROW and stmt=='fadr %0,[0]','unreviewed zero literal')
        else:require(r['name'] in ('*ADJBP_noKL10up_minus_one','*ADJBP_noKL10up_dynamic'),'unreviewed POINT literal')
        x=E['describe'](stmt.replace('['+payload+']','[%0]'),r,table)[0]
        x['text']=stmt;x['operand_template']=stmt.split(None,1)[1];x['literals']=[dict(kind='operand-value' if payload=='0' else 'byte-pointer-data',text=payload)];x['family']='template:'+hashlib.sha256((x['mnemonic']+' '+x['operand_template']).encode('ascii')).hexdigest()[:20];x['operand_printers']=re.findall(r'%(?:[A-Za-z]?\d+|@)',x['operand_template']);seq.append(x)
    return seq


def body(text,fn):
    m=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',text,re.M|re.S)
    require(m is not None,'missing generated function '+fn)
    return m[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('md','prefix','build-gcc','old-build-gcc','host-snapshot','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);require(sha(PARENT)=='6f3398a0644339a5b78038f4af1dd782456750799607e7b3621009129b0b5655','v229 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    old=load(OLD);require(sha(OLD)=='4a5b21e5132dabe5891968e53d98a9011608f8a5500fcf24c79d4e9da1fa1ac5','old inventory');current=load(a.md);root=ROOT.parent;gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(root/n)
            if c==h:continue
            if n in ('das/Makefile','das/das.c','das/DAS.SIXMD','das/das_native_runtime.h'):
                snap=a.host_snapshot/Path(n).name;require(sha(snap)==h,'qualified host snapshot '+n);drift[n]=dict(snapshot=str(snap),retained_sha256=h,current_sha256=c)
            else:
                d=prior['retained_source_drift'][n];repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n);drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==sha(a.build_gcc/'cc1')==prior['driver_selection']['cc1']==current['cc1_sha256'],'cc1')
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        for n,h in current['source_sha256'].items():require(sha(gcc/n)==h,'MD source '+n)
        return drift
    drift=bind();ancestry={PARENT.name:sha(PARENT),OLD.name:sha(OLD)}
    def evidence(final):
        f=M/final;q=load(f);ancestry[final]=sha(f)
        for n,h in q['manifests'].items():require(sha(M/n)==h,'evidence '+n);ancestry[n]=h
        return q
    q196=evidence('PDP6-GCC-PACKED-VOLATILE-PAIR-FINAL-20261206-V196A.json');require(q196['manifests'][OLD.name]==sha(OLD),'old MD binding')
    for n,h in load(M/'PDP6-GCC-PACKED-VOLATILE-PAIR-REBASE-20261206-V196A.json')['generated'].items():require(sha(a.old_build_gcc/n)==h,'old generated '+n)
    q200=evidence('PDP6-GCC-PACKED-SPLIT-FINAL-20261206-V200B.json');q225=evidence('PDP6-GCC-NARROW-FLOAT-FINAL-20261206-V225.json');q227=evidence('PDP6-GCC-FLOATING-JOIN-FINAL-20261206-V227.json');q228=evidence('PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V228.json')
    require(q228['synthetic_rebind_complete'] and q228['transaction_observer_rebind_complete'] and prior['producer_provenance_rebind_complete'],'current repair evidence');require(q225['corrected_patterns']==4 and q225['new_positive_guest_runs']==32 and q225['old_negative_guest_runs']==8,'narrow repair evidence')
    require(current['actual_cc1_states']==old['actual_cc1_states'] and len(current['actual_cc1_states'])==64 and not current['unresolved_profile_atoms'],'profile identity');require(current['generated_codes_sha256']==old['generated_codes_sha256'],'code map')
    newtext=(a.build_gcc/'insn-output.c').read_text();oldtext=(a.old_build_gcc/'insn-output.c').read_text();require(sha(a.build_gcc/'insn-output.c')==current['generated_output_sha256'] and sha(a.old_build_gcc/'insn-output.c')==old['generated_output_sha256'],'output identity')
    regenerated=subprocess.check_output([a.build_gcc/'genoutput','pdp10.md'],cwd=backend);require(regenerated==(a.build_gcc/'insn-output.c').read_bytes(),'regenerated output');require(subprocess.check_output([a.build_gcc/'gencodes','pdp10.md'],cwd=backend)==(a.build_gcc/'insn-codes.h').read_bytes(),'regenerated codes')
    parsed,atoms=E['MD']['inventory'](backend/'pdp10.md',newtext);require(parsed==current['definitions'] and atoms==current['context_atoms'],'independent MD parse')
    oldrows={r['id']:r for r in old['definitions']};rows={r['id']:r for r in parsed};require(len(rows)==len(oldrows)==568 and set(rows)==set(oldrows),'MD domain')
    splitids={k+':'+n for k,n in q200['changed_md_definitions']};narrowids={'define_insn:'+n for n in NARROW};changed={k for k in rows if rows[k]['sha256']!=oldrows[k]['sha256']};require(changed==splitids|narrowids,'unexpected MD delta');require({k for k in rows if rows[k].get('profiles')!=oldrows[k].get('profiles')}=={'define_insn:*movsi_nocache'},'guard change')
    delta=[dict(id=k,previous_sha256=oldrows[k]['sha256'],current_sha256=rows[k]['sha256'],evidence='v200b split repair and v228/v229 rebind' if k in splitids else 'v225 narrow conversion and v226/v227 rebind') for k in sorted(changed)]
    header=(backend/'pdp10.h').read_text()
    for definition in (r'CPU_166\s+0x01\b',r'CPU_MASK\s+0x0*[Ff][Ff]\b',r'TARGET_CPU\s+\(target_flags & CPU_MASK\)',r'TARGET_166\s+\(TARGET_CPU == CPU_166\)'):
        require(re.search(r'^#define '+definition,header,re.M),'Type 166 guard '+definition)
    require(all(x['target_flags']&255==1 for x in current['actual_cc1_states'].values()),'Type 166 branch profile')
    # Match the actual frozen assembler table; no assumption about V9.
    require(sha(a.host_snapshot/'das.c')==prior['source_sha256']['das/das.c'],'host table snapshot');table=E['OLD']['mnemonic_table'](a.host_snapshot/'das.c')
    # The fixed JCRY0 mapping and suffix predicate remain source-checked.
    # DAS's fixed-AC aliases now use packed table entries, rather than
    # the pre-v163 conditional parser. Decode the actual V8 source.
    alias=(a.host_snapshot/'das.c').read_text().split('static int lookup_fixed_ac_alias',1)[1].split('return 0;',1)[0]
    require('*op = group < 2U ? 0254U + group : 0677U + group;' in alias and '*ac = (unsigned int)(entry & DAS_W(017));' in alias,'alias decoder')
    for name,(op,ac) in E['FIXED'].items():
        value=re.search(r'DAS_W\((0[0-7]+)\),?\s*/\* '+name+r' \*/',alias);require(value is not None,'missing alias '+name);entry=int(value[1],8);group=(entry>>4)&3
        require((0o254+group if group<2 else 0o677+group,entry&15)==(op,ac),'alias value '+name)
    code=(backend/'pdp10.c').read_text();block=code.split('condition_string (condition)',1)[1].split('/* Decode PS',1)[0]
    require(re.search(r'"", "L", "E", "LE", "A", "GE", "N", "G"',block),'condition suffix table')
    for name,n in (('LT',1),('EQ',2),('LE',3),('GE',5),('NE',6),('GT',7)):
        require('case %s: return string[%d];'%(name,n) in block,'condition mapping '+name)
    for predicate,codes in (('pdp10_comparison_operator',('EQ','NE','LT','LE','GT','GE')),('pdp10_equality_operator',('EQ','NE'))):
        b=code.split('\n'+predicate+' (op, mode)',1)[1].split('\n}',1)[0];require(set(re.findall(r'\b(?:EQ|NE|LT|LE|GT|GE)\b',b))==set(codes),'predicate '+predicate)
    static=[];dynamic=[];lowering=[];excluded=[];metadata=[];enc={};oldemit=(a.old_build_gcc/'insn-emit.c').read_text();emit=(a.build_gcc/'insn-emit.c').read_text();require(subprocess.check_output([a.build_gcc/'genemit','pdp10.md'],cwd=backend)==(a.build_gcc/'insn-emit.c').read_bytes(),'regenerated emit')
    def append_enc(seq):
        for s in seq:
            for e in s.get('encodings',[]):enc[e['name']]=e
    for r in parsed:
        k=r['id'];prev=oldrows[k]
        if r['classification']=='metadata':metadata.append(k);continue
        for g in r['generated']:
            fmt=g['output_format'];code=g['code'];role=g['role']
            if r['classification']=='excluded':excluded.append(dict(id=k,code=code,role=role,reason=r['exclusion_reason']));continue
            if fmt in (1,2):
                for alt in r['alternatives']:
                    t=alt.get('template',r['action'][1:-1]);seq=describe(t,r,table);append_enc(seq);static.append(dict(id=alt['id'],definition=k,code=code,template=t,sequence=seq,constraints=alt['constraints']))
            elif fmt==3:
                b=body(newtext,'output_%d'%code);q=dict(id=k,code=code,alternatives=[x['id'] for x in r['alternatives']],generated_body_sha256=hashlib.sha256(b.encode('ascii')).hexdigest(),calls=E['source_calls'](b,r'output_asm_insn|pdp10_\w+|sprintf|strcat|strcpy|snprintf'),status='context-review-required')
                if k in narrowids:
                    mask,pair=NARROW[r['name']];first=r'andi %0,'+mask+r'\;tlo %0,0233000\;';yes=first+(r'movei %Z0,0\;fadr %0,%Z0' if pair else 'fadr %0,[0]');no=first+'fadri %0,0'+(r'\;movei %Z0,0' if pair else '')
                    # Require exact source action and generated branch order.
                    pattern=r'\s*if \(TARGET_166\)\s*return "'+re.escape(yes)+r'";\s*return "'+re.escape(no)+r'";\s*'
                    require(re.fullmatch(pattern,r['action'].strip()[1:-1]),'narrow source branch '+k);require(yes.replace(r'\;',r'\n\t') in b and no.replace(r'\;',r'\n\t') in b,'generated narrow branches '+k);seq=describe(yes,r,table);append_enc(seq);q.update(status='qualified-v225-conversion-sequence',sequence=seq,excluded_branch=no,exclusion_reason='TARGET_166 true in all supported profiles; later CPU branch excluded',evidence=['PDP6-GCC-NARROW-FLOAT-FINAL-20261206-V225.json','PDP6-GCC-FORM-REBIND-20261206-V226.json'])
                else:
                    ob=body(oldtext,'output_%d'%code);require(b==ob,'changed ordinary dynamic action '+k);q['same_generated_body_as_v196a']=True
                dynamic.append(q)
            elif fmt==0:
                fn='gen_'+(r['name'] if role=='define_expand' else ('split_' if role=='split' else 'peephole2_')+str(code));b=body(emit,fn);ob=body(oldemit,fn);same=b==ob;require(same or k=='define_expand:movsi','unexpected lowering body delta '+k);lowering.append(dict(id=k+('/split' if role=='split' else ''),code=code,role=role,function=fn,body_sha256=hashlib.sha256(b.encode('ascii')).hexdigest(),same_generated_body_as_v196a=same,calls=E['source_calls'](b,r'gen_\w+|emit_\w+|pdp10_\w+|force_reg|expand_\w+'),status='context-review-required'))
            else:raise ValueError('unknown generated format')
    require(len(static)==382 and len(dynamic)==125 and len(lowering)==104 and len(excluded)==87 and len(metadata)==6,'producer domain')
    want={a['id'] for r in parsed if r['classification']=='candidate' and any(g['output_format'] for g in r['generated']) for a in r['alternatives']};E['reconcile_outputs'](want,static,dynamic);require(len(want)==577,'output domain');require(sum(len(r['alternatives']) for r in dynamic)==195,'dynamic domain')
    require(len([r for r in lowering if not r['same_generated_body_as_v196a']])==1,'lowering delta')
    # Join mnemonic opcodes to the already qualified finite ledger and
    # exact retained historical samples. Do not copy form acceptance to
    # a new operand shape just because the opcode has a historical row.
    fp=M/'PDP6-GCC-FORM-REBIND-20261206-V227.json';require(sha(fp)==q227['manifests'][fp.name],'form ledger');forms=load(fp)['forms'];require(len(forms)==2254,'form count');byop=defaultdict(list)
    for f in forms:byop[f['form'][0]].append(f['form'])
    histfinal=M/'PDP6-GCC-PRICE-LEDGER-FINAL-20261206-V217.json';q=load(histfinal);hfile=M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json';require(sha(hfile)==q['manifests'][hfile.name],'historical price ledger');ancestry[histfinal.name]=sha(histfinal);ancestry[hfile.name]=sha(hfile);history=load(hfile)['historical_sample_sha256'];sample_index=defaultdict(dict)
    for n,h in history.items():
        require(sha(M/n)==h,'historical sample '+n)
        with (M/n).open() as f:
            count=Counter(r['opcode_octal'] for r in csv.DictReader(f,delimiter='\t'))
        for op,num in count.items():
            if re.fullmatch('[0-7]{3}',op):sample_index[op][n]=num
    staticops={e['opcode'] for r in static for s in r['sequence'] for e in s.get('encodings',[])};missing=staticops-set(byop);require(len(staticops)==177 and len(missing)==62 and missing<=set(sample_index),'static opcode evidence domain')
    opindex=[dict(opcode=op,observed_form_count=len(byop[op]),historical_samples=sample_index[op],status='observed-opcode-context-review' if op in set(f['form'][0] for f in forms) else 'historical-opcode-only-context-review') for op in sorted(staticops)]
    a.work.mkdir();probe=E['encoder_probe']((a.prefix/'bin/pdp10-dec-none-as').resolve(),a.work,enc)
    controls=E['negative_controls'](want,static,dynamic,rows,table)
    require(len(controls)==6,'negative control domain')
    require(bind()==drift,'source change during audit')
    inputs=[Path(__file__)]+[ROOT/'tools'/n for n in ('inventory-gcc-pdp6-emission-v123.py','inventory-gcc-pdp6-md-v122.py','inventory-p10perf-source-v2.py')]
    result=dict(schema='gcc-pdp6-source-inventory-v230',evidence_source_sha256={str(n.relative_to(ROOT.parent)):sha(n) for n in inputs},parent_sha256=sha(PARENT),script_sha256=sha(Path(__file__)),md_inventory_sha256=sha(a.md),ancestry_sha256=ancestry,retained_source_drift=drift,cc1_sha256=sha(lib/'cc1'),md_delta=delta,static_paths=static,dynamic_roots=dynamic,lowering_roots=lowering,excluded=excluded,metadata=metadata,static_opcode_index=opindex,historical_sample_sha256=history,encoder_probe=probe,negative_controls=controls,counts=dict(definitions=568,generated=563,profiles=64,static_paths=382,dynamic_roots=125,dynamic_paths=195,lowering_roots=104,excluded=87,metadata=6,static_opcodes=177,static_unobserved_opcodes=62),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 577 output paths, 104 lowering roots; 62 additional static opcodes have historical samples; exact context join remains open',flush=True)


if __name__=='__main__':main()
