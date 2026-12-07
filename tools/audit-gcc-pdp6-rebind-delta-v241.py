#!/usr/bin/env python3
"""Consolidate v240 evidence using its exact loaded ELF data-only delta.

Fresh replays and retained machine/producer witnesses are distinguished.
This audit never turns bounded output witnesses into RTL reachability or
semantic closure. Every carried witness has the same output template and
executable instruction bytes, or is the explicitly repaired DIV literal.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'
SCRIPTS={
 'runtime':'recheck-gcc-pdp6-runtime-v241.py',
 'floating':'audit-gcc-pdp6-floating-plain-v241.py',
 'injections':'audit-gcc-pdp6-injection-rebind-v241.py',
 'supplementary-provenance':'audit-gcc-pdp6-supplementary-provenance-v241.py',
 'controls':'test-gcc-pdp6-provenance-controls-v241.py',
 'image-forms':'audit-gcc-pdp6-image-forms-v241.py',
 'observer':'verify-gcc-pdp6-observer-rebind-v241.py',
 'index-retained':'audit-gcc-pdp6-index-retained-v241.py',
 'elf-delta':'audit-gcc-pdp6-elf-delta-v241.py',
 'annotated':'audit-gcc-pdp6-annotated-delta-v241.py',
 'printer-delta':'audit-gcc-pdp6-printer-delta-v241.py',
}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def strip(r,*keys):return {k:v for k,v in r.items() if k not in keys}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build','old-build','work','hooks','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;root=ROOT.parent;prior=load(PARENT);require(sha(PARENT)=='dec8fb1393607b98e5412d02bdbc58766ba18177709de282c4c8b685738944fe','parent')
    ancestry={};parents={};p=prior
    for n in (PARENT.name,'PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json','PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json','PDP6-GCC-REBIND-FINAL-20261206-V237.json','PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json','PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json'):
        f=M/n;require(n==PARENT.name or sha(f)==p['parent_sha256'],'lineage '+n);p=load(f);parents[p['checkpoint']]=p;ancestry[n]=sha(f)
        for k,h in p['manifests'].items():require(sha(M/k)==h,'manifest '+k);ancestry[k]=h
    def bound(v,n):
        require(sha(M/n)==parents[v]['manifests'][n],'bound '+n);return load(M/n)
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'evidence source '+n)
    drift={}
    for n,h in prior['source_sha256'].items():
        c=sha(root/n)
        if c==h:continue
        d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
        drift[n]=dict(d,current_sha256=c)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc=lib/'cc1';ccsha=sha(cc);require(ccsha==prior['driver_selection']['cc1']==sha(a.build/'cc1'),'compiler')
    require(not (a.prefix/'bin/kcc').exists(),'KCC isolation')
    for n,h in prior['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in prior['generated'].items():require(sha(a.build/n)==h,'generated '+n)
    reports={};hashes={};scripts={}
    for tag,s in SCRIPTS.items():
        f=w/(tag+'-v241.json');r=load(f);reports[tag]=r;hashes[tag]=sha(f);scripts[s]=sha(ROOT/'tools'/s);require(r['parent_sha256']==sha(PARENT) and r['script_sha256']==scripts[s] and r.get('cc1_sha256',r.get('driver_selection',{}).get('cc1'))==ccsha,'report binding '+tag);require(r['source_complete'] is False and r['deployment_ready'] is False,'report gate '+tag)
    proof=reports['elf-delta'];require(proof['old_cc1_sha256']==prior['old_driver_selection']['cc1'] and proof['generated']==prior['generated'] and len(proof['negative_controls'])==4,'ELF proof')
    E=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-elf-delta-v241.py'));old=E['Elf']((a.old_build/'cc1').read_bytes());new=E['Elf'](cc.read_bytes());require(E['verify'](old.data,new.data,proof['symbols'])==proof['proof'],'ELF verification repeat')
    # The complete compiled table includes candidates and exclusions.
    base=proof['symbols']['insn_data'];nm=subprocess.check_output(['nm','-S',cc],text=True);require(any(int(x[1],16)==563*40 for l in nm.splitlines() if len(x:=l.split())==4 and x[3]=='insn_data'),'table extent')
    templates=[];diff=[];formats=Counter()
    for code in range(563):
        addr=base+40*code;v=struct.unpack_from('<QQQQBBBB',old.data,old.offset(addr));u=struct.unpack_from('<QQQQBBBB',new.data,new.offset(addr));require(v==u,'table metadata '+str(code));out=v[1];fmt=v[-1];formats[fmt]+=1
        if fmt not in (1,2):continue
        for alt in range(1 if fmt==1 else v[-2]):
            x=old.string(out if fmt==1 else old.pointer(out+8*alt));y=new.string(out if fmt==1 else new.pointer(out+8*alt));templates.append(dict(code=code,alternative=alt,template=y.decode('ascii')))
            if x!=y:diff.append((code,alt,x,y))
    require(len(templates)==475 and diff==[(184,2,b'div %0,[%D2]',b'div %0,[%2]')],'actual template delta')
    rt=reports['runtime'];oldrt=bound('v237','PDP6-GCC-RUNTIME-RECHECK-20261206-V237.json');require(rt['archive_sha256']==prior['archive_sha256'] and rt['archive_members']==263 and rt['gcc_objects']==oldrt['gcc_objects'] and len(rt['gcc_objects'])==72 and rt['changed_g3_objects']==0,'runtime');require(rt['kcc_runtime_sha256']==oldrt['kcc_runtime_sha256']==sha(w/'kcc-runtime-v241') and rt['kcc_requalified'] is False,'KCC recipe')
    for n,h in rt['archive_sha256'].items():
        f=w/'runtime-v241';p=f/('raw' if n.startswith('raw72/') else 'native')/Path(n).name if 'freestanding/' in n else f/'archives'/n;require(sha(p)==h,'rebuilt archive '+n)
    im=reports['image-forms'];oi=bound('v237','PDP6-GCC-IMAGE-FORMS-20261206-V237.json');require(im['runtime_report_sha256']==hashes['runtime'] and im['floating_report_sha256']==hashes['floating'],'image ancestry');require(all(im[k]==oi[k] for k in ('forms','policies','counts','natural','floating','hook_rows')),'image/form delta');require(len(im['forms'])==2254 and len(im['natural'])==924 and len(im['floating'])==126 and len(im['hook_rows'])==14,'image domain');require(sha(a.hooks/'hooks-v116.json')==im['hook_results_sha256']==oi['hook_results_sha256'],'hook evidence')
    inj=reports['injections'];oi2=bound('v237','PDP6-GCC-INJECTION-REBIND-20261206-V237.json');require(len(inj['injections'])==24 and [strip(x,'gdb_log_sha256') for x in inj['injections']]==[strip(x,'gdb_log_sha256') for x in oi2['injections']],'injection semantics');tx=reports['observer'];ot=bound('v237','PDP6-GCC-OBSERVER-VERIFY-20261206-V237.json');require(tx['transactions']==ot['transactions'] and tx['marked_intervals']==1536 and tx['image_report_sha256']==hashes['image-forms'] and tx['report_sha256']==hashes['injections'],'transaction replay')
    co=reports['controls'];oc=bound('v237','PDP6-GCC-PROVENANCE-CONTROLS-20261206-V237.json');require(co['declaration_probes']==5832 and [strip(r,'trace_log_sha256') for r in co['rows']]==[strip(r,'trace_log_sha256') for r in oc['rows']] and strip(co['fallback'],'log_sha256')==strip(oc['fallback'],'log_sha256') and [strip(r,'log_sha256') for r in co['declaration_rows']]==[strip(r,'log_sha256') for r in oc['declaration_rows']],'control semantics')
    # Reuse the index-form intervals only after the actual source and
    # object identity of all 16 current compiler cells was rechecked.
    ix=bound('v237','PDP6-GCC-INDEX-FORMS-20261206-V237.json');cur=reports['index-retained'];require(cur['index_cells']==16 and cur['store_cells']==4 and {r['cell']:r['object_sha256'] for r in cur['rows']}=={r['cell']:r['object_sha256'] for r in ix['cells']},'AC0 source rebind');require(ix['new_forms']==8 and ix['combined_bounded_forms']==2262 and not {tuple(r['form']) for r in ix['new_joins']} & {tuple(r['form']) for r in im['forms']},'form domain')
    oldwork=Path(parents['v237']['private_work']);require(sha(oldwork/'index-forms-v237/samples.tsv')==ix['samples_sha256'] and sha(oldwork/'index-forms-v237/vectors.tsv')==ix['vectors_sha256'],'AC0 intervals')
    ann=reports['annotated'];require(ann['elf_report_sha256']==hashes['elf-delta'] and ann['identical']==924 and ann['repaired_template_observed']==0,'annotated corpus');an={r['cell']:r for r in ann['rows']};require(len(an)==924,'annotation cells')
    for r in ann['rows']:
        d=w/'annotated-v241'/r['cell'];require(sha(d/'old.s')==sha(d/'new.s')==r['assembly_sha256'] and sha(d/'oracle.c')==r['source_sha256'],'annotation artifacts '+d.name)
    df=('caller','site','store','sign','width','pos','reg_mode','reg','operand_mode','operand','nested','derived','reconstruct','reload_completed','count')
    sf=('branch','mode','address','scalar_flag','in_struct','volatile','metadata','type','precision','align','offset','size','caller','site','reload_completed','count')
    def parse(txt,prefix,fields):
        found=[dict(zip(fields,json.loads(l[len(prefix)+6:]))) for l in txt.splitlines() if l.startswith(prefix+'TRACE ')];require(re.findall(r'^'+prefix+r'TRACE_DONE (\d+) 0$',txt,re.M)==[str(sum(t['count'] for t in found))],'trace completion');return found
    retained=[];fresh=[]
    for tag,rname in (('provenance','PROVENANCE-REBIND'),('supplementary-provenance','SUPPLEMENTARY-PROVENANCE')):
        ref=bound('v237','PDP6-GCC-'+rname+'-20261206-V237.json');require(len(ref['rows'])==(844 if tag=='provenance' else 80),'old trace domain')
        if tag=='supplementary-provenance':require([strip(r,'command_sha256','trace_log_sha256') for r in reports[tag]['rows']]==[strip(r,'command_sha256','trace_log_sha256') for r in ref['rows']],'supplementary semantics')
        for r in ref['rows']:
            n=r['cell'];d=oldwork/(tag+'-v237')/n;require(sha(d/'trace.log')==r['trace_log_sha256'] and sha(d/'oracle.c')==r['input_sha256']==an[n]['source_sha256'] and sha(d/'oracle.s')==r['assembly_sha256']==an[n]['plain_sha256'] and sha(d/'command.json')==r['command_sha256'],'retained trace '+n);retained.append(n)
            if tag!='provenance':continue
            f=w/'provenance-v241'/n/'trace.log'
            if not f.exists():continue
            txt=f.read_text()
            if 'exited normally' not in txt:continue
            require('TRACE_ERROR' not in txt and 'Python Exception' not in txt and parse(txt,'',df)==r['trace_rows'],'fresh producer '+n);require([json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')]==r['split_rows'] and [json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')]==r['late_rows'],'fresh split/late '+n)
            if r['scalar_rows'] is not None:require(parse(txt,'SCALAR ',sf)==r['scalar_rows'],'fresh scalar '+n)
            require(sha(f.parent/'oracle.s')==r['assembly_sha256'] and sha(f.parent/'oracle.c')==r['input_sha256'] and Path(load(f.parent/'command.json')[0]).resolve()==cc.resolve(),'fresh trace artifact '+n);fresh.append(dict(cell=n,trace_sha256=sha(f),command_sha256=sha(f.parent/'command.json')))
    require(len(set(retained))==924 and fresh,'producer domain')
    # Two full count profiles finished before the redundant repeat was
    # stopped; verify their printer and machine object identities.
    ct=bound('v237','PDP6-GCC-COUNT-CONTEXT-REBIND-20261206-V237.json');complete=[]
    for r in ct['profiles']:
        d=w/'count-v241'/r['profile'];f=d/'gdb.log'
        if not f.exists() or 'exited normally' not in f.read_text():continue
        require(sha(d/'printer.s')==r['printer_sha256'] and sha(d/'probe.dobj')==r['object_sha256'] and sha(d/'seed.s')==r['seed_sha256'],'complete count profile '+r['profile']);complete.append(dict(profile=r['profile'],cases=r['cases'],printer_sha256=r['printer_sha256'],object_sha256=r['object_sha256'],log_sha256=sha(f)))
    require(len(complete)==2,'complete count profiles');pr=reports['printer-delta'];require(pr['elf_report_sha256']==hashes['elf-delta'] and pr['retained_intervals']==16618+130176+41664,'printer evidence')
    inv=bound('v237','PDP6-GCC-REBIND-AUDIT-20261206-V237.json');md=bound('v240','PDP6-GCC-MD-INVENTORY-20261206-V240.json');omd=bound('v236','PDP6-GCC-MD-INVENTORY-20261206-V236.json');curmd={g['code']:(r,g) for r in md['definitions'] for g in r.get('generated',[])};oldmd={g['code']:(r,g) for r in omd['definitions'] for g in r.get('generated',[])};require(len(curmd)==len(oldmd)==563 and md['actual_cc1_states']==omd['actual_cc1_states'],'MD domain');require({c for c,(r,g) in curmd.items() if r['sha256']!=oldmd[c][0]['sha256']}=={184},'MD change scope')
    paths={r['id']:dict(r) for r in inv['static_paths']};require(len(paths)==382,'static domain')
    for version,name,status in (('v238','PDP6-GCC-LOGIC-CONTEXT-20261206-V238.json','synthetic-logic-printer-machine-context'),('v239','PDP6-GCC-MOVE-ARITH-20261206-V239.json','synthetic-move-arith-printer-machine-context')):
        for r in bound(version,name)['paths']:
            x=paths[r['id']];require(x['status']==r['previous_status'],'historical path state');
            if x['status']=='unobserved-template-context-review':x.update(status=status,evidence=version)
    require(dict(Counter(x['status'] for x in paths.values()))==prior['static_path_states'],'prior static domain')
    for x in paths.values():
        r,g=curmd[x['code']];alt=next(y for y in r['alternatives'] if y['id']==x['id']);require(g==oldmd[x['code']][1] and alt['constraints']==x['constraints'] and r['operands']==x['operands'],'current operands '+x['id']);t=alt.get('template',r['action'][1:-1]);x['definition_sha256']=r['sha256']
        if x['id']=='define_insn:*DIV/alt2':
            require(x['template']=='div %0,[%D2]' and t=='div %0,[%2]' and x['length']==1,'DIV template');x.update(template=t,status='synthetic-div-literal-context',evidence='div-literal-v240');s=dict(x['sequence'][0]);s.update(text=t,operand_template='%0,[%2]',operand_printers=['%0','%2'],literals=[dict(kind='operand-value',text='%2')],family='template:'+hashlib.sha256(b'DIV %0,[%2]').hexdigest()[:20]);x['sequence']=[s]
        else:require(t==x['template'],'unchanged template '+x['id'])
    div=bound('v240','PDP6-GCC-DIV-LITERAL-REGRESSION-20261206-V240.json');require(div['cc1_sha256']==ccsha and div['samples']==252 and div['positive_checks']==504 and div['negative_guest_runs']==24,'DIV witness')
    states=dict(Counter(x['status'] for x in paths.values()));require(states['unobserved-template-context-review']==117 and states['synthetic-div-literal-context']==1,'current static domain')
    S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-source-inventory-v230.py'));out=(a.build/'insn-output.c').read_text();emit=(a.build/'insn-emit.c').read_text()
    for x in inv['dynamic_roots']:require(hashlib.sha256(S['body'](out,'output_%d'%x['code']).encode('ascii')).hexdigest()==x['generated_body_sha256'],'dynamic body '+x['id'])
    for x in inv['lowering_roots']:require(hashlib.sha256(S['body'](emit,x['function']).encode('ascii')).hexdigest()==x['body_sha256'],'lowering body '+x['id'])
    result=dict(schema='gcc-pdp6-rebind-delta-v241',parent_sha256=sha(PARENT),manifest_sha256=ancestry,cc1_sha256=ccsha,report_sha256=hashes,script_sha256=sha(Path(__file__)),scripts_sha256=scripts,retained_source_drift=drift,actual_table_formats=dict(formats),actual_templates=templates,static_paths=list(paths.values()),static_path_states=states,dynamic_roots=inv['dynamic_roots'],lowering_roots=inv['lowering_roots'],excluded=inv['excluded'],metadata=inv['metadata'],source_inventory_counts=inv['source_inventory_counts'],retained_producer_cells=retained,fresh_main_producer_cells=fresh,fresh_supplementary_cells=80,complete_count_profiles=complete,selected_printer_cases=pr['fresh_selected_cases'],retained_static_intervals=pr['retained_intervals'],qualified_observed_forms=2262,scope='Finite loaded executable delta proof and exact current annotated outputs; historical producer and machine evidence retained, selected fresh replay. Not full new trace or RTL semantic closure.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 563 table entries / 475 strings; 260 static witnesses;',len(fresh),'fresh main traces; 80 fresh supplementary traces; 2262 observed forms',flush=True)

if __name__=='__main__':main()
