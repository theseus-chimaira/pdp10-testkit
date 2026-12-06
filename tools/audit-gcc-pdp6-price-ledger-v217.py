#!/usr/bin/env python3
"""Consolidate the finite v208 emitted inventory, not source acceptance.

Verify the complete v208-v216 chain and regenerate vector identities
and exact per-form sample ranges. Retain the source freeze for DAS.
No new emulator run, no promotion of an isolated timing to batch cost.
"""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import tempfile

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
STAGES=(('EMITTED','208'),('ADDRESS','209'),('CONTROL','210'),('SHIFT','211'),
        ('BYTE','212A'),('MULDIV','213'),('BLT','214'),('STACK','215'),('RELOCATION','216'))
ANCHOR='3907ea40a66c1c42bfe4665c12eb6c83bedada84104176c97ec3df06f9ba5b26'
LEDGER='PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
ALIAS='PDP6-GCC-WORD-ALIAS-PRICE-20261206-V208.json'
SPECS={
 'ADDRESS':('address-price-v209','context-address',None,'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o'),
 'CONTROL':('control-price-v210','context-family','control','%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d'),
 'SHIFT':('shift-price-v211','context-family','shift-count','%d %03o %d %d %06o %06o %012o %012o %012o %d'),
 'BYTE':('byte-price-v212a','context-family','byte-pointer','%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o'),
 'MULDIV':('muldiv-price-v213','context-family','multiply-divide','%d %03o %d %d %06o %06o %d %012o %012o %012o %012o %012o %012o'),
 'BLT':('blt-price-v214','context-family','block-length-overlap','%d %d %d %06o %06o %06o %d %06o %012o'),
 'STACK':('stack-price-v215','context-family','stack','%d %03o %d %06o %06o %06o %012o %012o %012o %d'),
 'RELOCATION':('relocation-price-v216','context-relocation',None,'%d %03o %d %06o %012o %012o')}
POLICIES={
 'fixed':('isolated-sample-class','Direct disjoint operand or immediate class only; sampled min/max are not general bounds.','Use existing admitted cost hook or heuristic; no exact timing outside sampled class.'),
 'alias':('bounded-formula','Direct operand equals AC; 78 operand patterns across every AC.','No indexed/indirect alias inference; use applicable reviewed model or retain unknown exact timing.'),
 'ADDRESS':('bounded-formula','Actual full-width index; zero or one indirect hop; pointer disjoint; final AC/core operand including aliases.','Longer paths, pointer alias and out-of-bank addresses not covered. Require separate EA evidence.'),
 'CONTROL':('bounded-formula','Actual AC/I/X; compare/skip/mask, jump taken/not taken, JFCL flag classes.','No arbitrary flag/interrupt or branch-target timing; other contexts require separate evidence.'),
 'SHIFT':('bounded-formula','EA count, not memory fetch; signed nine-bit count classes; paired result and selected flags.','No indirect paths or other processor contexts inferred.'),
 'BYTE':('bounded-formula','Valid widths 1..36 and selected positions, outer EA, inner unit index/core indirect, IBP even Y.','Arbitrary inner indices, longer indirection, IBP carry/wrap and invalid fields need separate evidence.'),
 'MULDIV':('bounded-formula','Successful signed arithmetic, canonical paired operands and emitted indexed MUL.','Minimum negative input, exceptional division, overflow and flags not newly qualified.'),
 'BLT':('bounded-formula','Nonwrapping forward blocks, selected lengths <=100, control AC outside block; final control AC unspecified.','No exact price for arbitrary lengths, wrap, restart, code/control-AC overlap.'),
 'STACK':('bounded-formula','AC17, nonwrapping RH, selected LH carries/PDL flag, executive return word, operand/top/index aliases.','SP register alias, RH wrap, interrupt delivery and other return contexts need separate evidence.'),
 'RELOCATION':('conditional-formula','RH18 resolved by linker; actual G4 addresses and all fast AC classes, including alias.','No unconditional pre-link price; outside-bank and unresolved targets require address evidence.'),
 'terminal':('terminal-no-interval','HALT has no subsequent IT0.','Do not invent a finite instruction interval or claim zero execution time.')}


def load(p):return json.loads(p.read_text())


def name(stage,version,final=False):
    return 'PDP6-GCC-%s-PRICE-%s20261206-V%s.json'%(stage,'FINAL-' if final else '',version)


def verify_sources(root,entries):
    for n,h in entries.items():require(sha(root/n)==h,'evidence source drift '+n)


def unique_forms(rows):
    result={}
    for r in rows:
        f=tuple(r['form']);require(len(f)==7 and f not in result,'duplicate or malformed form '+str(f));result[f]=r
    return result


def validate_join(base,joined):
    require(set(base)==set(joined),'missing or unexpected form')
    for f,r in joined.items():
        require(r['form']==list(f) and r['original_status']==base[f]['status'],'form disposition mismatch')
        source=base[f]
        policy={'fixed-class':'fixed','context-alias':'alias','terminal':'terminal'}.get(source['status'])
        if policy is None:
            matches=[k for k,(_,status,family,_) in SPECS.items()
                     if status==source['status'] and (family is None or family==source['family'])]
            require(len(matches)==1,'ambiguous or unknown source policy')
            policy=matches[0]
        require(r['policy']==policy and r['evidence'],'wrong or missing policy/evidence')
        require(r['classification']==POLICIES[policy][0],'classification mismatch')


def verify_rows(path,report,expected,kind):
    with path.open() as src:
        for i,r in enumerate(csv.DictReader(src,delimiter='\t')):
            require(i<len(expected),'extra sample')
            require(int(r['parameter'])==i and int(r['opcode_octal'],8)==expected[i] and int(r['ticks'])>0,'sample key/opcode mismatch '+kind)
            require(r['control_transfer'] in ('0','1'),'invalid control result')
        require(i+1==len(expected)==report['samples'],'sample count '+kind)


def ranges(stage,report,samples):
    script,status,family,fmt=SPECS[stage];a=runpy.run_path(str(ROOT/'tools'/('audit-gcc-pdp6-'+script+'.py')))
    fs=[tuple(f) for f in report['forms']];require(len(fs)==len(set(fs)),'duplicate report forms')
    groups=defaultdict(list)
    for f in fs:groups[f[:6] if stage in ('ADDRESS','CONTROL') else f].append(f)
    order=sorted(groups) if stage in ('ADDRESS','CONTROL','SHIFT','RELOCATION') else list(groups)
    extra=()
    if stage=='MULDIV':
        ea=runpy.run_path(str(a['EA']))
        with a['FIXED'].open() as src:fixed={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(src,delimiter='\t') if r['address_form']=='0'}
        extra=(fixed,ea)
    if stage=='RELOCATION':
        sites={(r['archive'],r['offset'],r['instruction_offset']):r for r in report['sites']}
        extra=({k:set(r['linked_addresses']) for k,r in sites.items()},sites)
    h=hashlib.sha256();expected=[];result={}
    for key in order:
        start=len(expected)
        arg=[key] if stage in ('ADDRESS','RELOCATION') else [list(groups[key][0])]
        for v in a['cases'](arg,*extra):
            if stage in ('ADDRESS','CONTROL','SHIFT','BYTE'):v=v[0]
            require(v[0]==len(expected)-start,'local vector key')
            if stage=='BLT':op=0o251
            else:op=v[1]
            require(op==int(key[0],8),'form opcode')
            v=(len(expected),*v[1:])
            if stage=='STACK':v=(*v[:-1],v[0]%16)
            h.update(((fmt%v)+'\n').encode('ascii'));expected.append(op)
        require(len(expected)>start,'empty sample range')
        for f in groups[key]:result[f]=[start,len(expected)-1]
    require(h.hexdigest()==report['vectors_sha256'],'regenerated vector hash '+stage)
    verify_rows(samples,report,expected,stage)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','snapshot','output'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    chain={};prev=M/'PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json';finals={};refs={}
    for stage,version in STAGES:
        path=M/name(stage,version,True);j=load(path)
        require(j['parent_sha256']==sha(prev),'parent chain '+version)
        require(not j['source_complete'] and not j['deployment_ready'],'premature acceptance')
        for n,h in j['manifests'].items():require(sha(M/n)==h,'manifest drift '+n);refs[n]=h
        finals[stage]=j;chain[path.name]=sha(path);prev=path
    require(sha(prev)==ANCHOR,'v216 anchor')
    old=finals['EMITTED'];latest=finals['RELOCATION'];raw=gzip.decompress((M/LEDGER).read_bytes())
    require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'uncompressed ledger');inventory=json.loads(raw);del raw
    cc1=inventory['cc1_sha256'];lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==cc1,'cc1 drift')
    for n,h in latest['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in latest['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    for j in finals.values():
        for key in ('archive_sha256','tools_sha256','driver_selection'):require(j[key]==latest[key],'candidate identity '+key)
    delta=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-relocation-price-v216.py'))['source_check'](root,latest,args.snapshot)
    require(delta==latest['retained_source_drift'],'DAS identity')
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'historical sample drift '+n)
    base=unique_forms(inventory['forms']);require(len(base)==2149,'inventory count')
    require(Counter(r['status'] for r in base.values())==inventory['form_states'],'original classes')
    states=dict(inventory['form_states']);states['isolated-alias-qualified']=states.pop('context-alias')
    require(states==old['form_states'],'v208 qualified alias classes')
    joined={};summaries={};evidence_sources={}
    def put(f,policy,evidence,**kw):
        require(f in base and f not in joined,'duplicate or unexpected join '+str(f))
        r=base[f];joined[f]=dict(form=list(f),original_status=r['status'],family=r['family'],classification=POLICIES[policy][0],policy=policy,evidence=evidence,linked_instances=r['linked_instances'],compiler_instances=r['compiler_instances'],runtime_member_instances=r['runtime_member_instances'],**kw)
    # Rebuild the original sample classes, not the broad opcode matches.
    legacy=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v1.py'))
    # The historical collector predates later PRICE-* TSVs. Give it exactly
    # the hash-bound input directory rather than changing its behavior.
    with tempfile.TemporaryDirectory(prefix='fixed-v217-',dir=args.output.parent) as tmp:
        for n in old['timing_manifest_sha256']:(Path(tmp)/n).symlink_to(M/n)
        legacy['evidence'].__globals__['DATA']=Path(tmp)
        sampled,fixed,hashes=legacy['evidence']()
    require(hashes==old['timing_manifest_sha256'],'historical sample set')
    for f,r in base.items():
        if r['status']=='fixed-class':
            rows=fixed[f[0],f[4],'direct'];ticks=[t for t,_ in rows];files=sorted({n for _,n in rows})
            require((len(ticks),min(ticks),max(ticks),files)==(r['sample_count'],r['sample_min'],r['sample_max'],r['evidence']),'fixed class drift '+str(f))
            put(f,'fixed',files,sample_class=[f[0],f[4],'direct'],sample_count=len(ticks),sample_min=min(ticks),sample_max=max(ticks))
        elif r['status']=='terminal':
            require(f==('254',4,0,0,'ac','none',0),'unexpected terminal');put(f,'terminal',[LEDGER])
    alias=load(M/ALIAS);verify_sources(root,alias['source_sha256']);evidence_sources.update(alias['source_sha256'])
    alias_script=ROOT/'tools/audit-gcc-pdp6-word-alias-v208.py';require(sha(alias_script)==alias['script_sha256'],'alias script drift')
    evidence_sources[str(alias_script.relative_to(root))]=sha(alias_script)
    require(alias['emitted_sha256']==old['emitted_uncompressed_sha256'] and alias['cc1_sha256']==cc1,'alias lineage')
    alias_tsv='PDP6-PRICE-WORD-ALIAS-20261206-V208.tsv';require(sha(M/alias_tsv)==alias['samples_sha256'],'alias sample digest')
    av=runpy.run_path(str(alias_script));model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    with (M/alias_tsv).open() as src:covered=av['check'](list(csv.DictReader(src,delimiter='\t')),model)
    require(set(map(tuple,alias['forms']))=={f for f,r in base.items() if r['status']=='context-alias'},'alias form set')
    for f in map(tuple,alias['forms']):
        require((int(f[0],8),f[1]) in covered,'alias key');put(f,'alias',[ALIAS,alias_tsv],sample_selector=dict(opcode=f[0],parameter_first=f[1]*78,parameter_last=f[1]*78+77))
    total=alias['samples'];summaries['alias']=dict(forms=45,samples=total)
    for stage,version in STAGES[1:]:
        final=finals[stage];report_name=name(stage,version);report=load(M/report_name)
        sample_name=next(n for n in final['manifests'] if n.endswith('.tsv'))
        require(report['parent_sha256']==final['parent_sha256'] and report['cc1_sha256']==cc1 and report['ledger_sha256']==refs[LEDGER],'report binding '+stage)
        require(report['source_sha256']==final['new_evidence_source_sha256'],'source binding '+stage)
        verify_sources(root,report['source_sha256']);evidence_sources.update(report['source_sha256'])
        require(report['samples']==final['new_isolated_timing_intervals'] and report['samples_sha256']==refs[sample_name] and final['repeated_report_vectors_samples_identical'],'sample binding '+stage)
        _,status,family,_=SPECS[stage];wanted={f for f,r in base.items() if r['status']==status and (family is None or r['family']==family)}
        require(set(map(tuple,report['forms']))==wanted,'form membership '+stage)
        rr=ranges(stage,report,M/sample_name)
        for f in sorted(wanted):put(f,stage,[report_name,sample_name],sample_selector=dict(parameter_first=rr[f][0],parameter_last=rr[f][1]))
        summaries[stage]=dict(forms=len(wanted),samples=report['samples'],scope=report['scope'],vector_sha256=report['vectors_sha256'])
        total+=report['samples'];print('PASS',stage,len(wanted),report['samples'],flush=True)
    validate_join(base,joined)
    # Independent negative controls on the consolidated form/evidence join.
    f=next(f for f,r in joined.items() if r['policy']=='ADDRESS');bad=dict(joined);bad.pop(f)
    controls=[]
    for label,check in [('missing-form',lambda:validate_join(base,bad)),('duplicate-form',lambda:unique_forms([*inventory['forms'],inventory['forms'][0]])),('wrong-policy',lambda:validate_join(base,{**joined,f:{**joined[f],'policy':'SHIFT'}})),('wrong-source-hash',lambda:verify_sources(root,{next(iter(evidence_sources)):'0'*64})),('wrong-manifest-hash',lambda:require(sha(M/ALIAS)=='0'*64,'manifest drift'))]:
        try:check()
        except ValueError:controls.append(label)
        else:raise ValueError('negative control accepted '+label)
    require(sum(r['linked_instances'] for r in joined.values())==old['linked_instruction_instances'],'linked count')
    require(sum(r['compiler_instances'] for r in joined.values())==old['compiler_instruction_instances'],'compiler count')
    require(sum(r['runtime_member_instances'] for r in joined.values())==old['runtime_instruction_instances'],'runtime count')
    report=dict(schema='gcc-pdp6-price-ledger-v217',parent_sha256=ANCHOR,chain_sha256=chain,manifest_sha256=refs,historical_sample_sha256=hashes,cc1_sha256=cc1,source_sha256=latest['source_sha256'],evidence_source_sha256=evidence_sources,script_sha256=sha(Path(__file__)),tools_sha256=latest['tools_sha256'],archive_sha256=latest['archive_sha256'],retained_source_drift=delta,current_das_requalified=False,
                policies={k:dict(classification=v[0],domain=v[1],outside=v[2]) for k,v in POLICIES.items()},global_policy='All timing is isolated executive core-code, single 16K core bank, fast AC, no interrupt; no arbitrary sequence or hardware price. Retain existing GCC admission guards and heuristic fallbacks, not new exact cost claims. Outside evidence domain remains unresolved for source acceptance.',
                original_counts=inventory['form_states'],v208_final_counts=old['form_states'],classification_counts=dict(Counter(r['classification'] for r in joined.values())),forms=[joined[f] for f in sorted(joined)],stage_summary=summaries,isolated_sample_rows=total,negative_controls=controls,v208_bounded_inventory_complete=True,source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(joined),'forms;',total,'isolated rows;',len(controls),'negative controls')


if __name__=='__main__':main()
