#!/usr/bin/env python3
"""Bind four original native register mask roots; no global rebind."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,guest=S['C'],S['guest']
ANCHOR='53253527789d5a324fb751fcfc6a9c26db0b04afd804591f437507246bae1c8d'
OLD='806e8bf90c0ad5272c9f90928c8dec34eb4c1bb18f38a384eb2fcc165944d731'
CC='2a711f2893fb45125db2ffbd93cc0a4c609fa4124447408352c889e693b3cd9e'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    parent=M/'PDP6-GCC-SIGNED-STOREHI-BOUNDED-20261207-V275.json'
    require(sha(parent)==ANCHOR,'v275')
    old=load(parent);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v276';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v276/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/config/pdp10/pdp10.md';f=ROOT.parent/key;b=w/'before-v276-pdp10.md'
    require(sha(b)==old['source_delta'][key]['new'],'source ancestry')
    before=b.read_text();after=f.read_text()
    i=before.index('(define_insn "*native_qi_reg_load"');j=before.index('(define_insn "*loadhi"',i)
    new='''  [(set (attr "length")
        (symbol_ref "REGNO (operands[0]) == REGNO (operands[1]) ? 1 : 2"))])'''
    require(before[i:j].count('  [(set_attr "length" "2")])')==4 and after==before[:i]+before[i:j].replace('  [(set_attr "length" "2")])',new)+before[j:],'exact MD delta')
    src={key:dict(old=sha(b),new=sha(f))}
    for k,h in old['source_delta'].items():
        if k!=key:require(sha(ROOT.parent/k)==h['new'],'unchanged source')
    reports={};scripts={}
    def report(name,tool,compiler):
        f=ROOT/'tools'/tool;r=load(w/(name+'.json'))
        require(r['cc1_sha256']==compiler and r['script_sha256']==sha(f) and not r['errors'],'report '+name)
        reports[name+'.json']=sha(w/(name+'.json'));scripts[tool]=sha(f)
        return r
    def files(d,r,pairs):
        for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))
    tool='test-gcc-pdp6-native-reg-length-v276.py'
    T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
    for name,compiler,dev in (('old-v276',OLD,72),('new-v276',CC,0)):
        r=report(name,tool,compiler)
        require(r['rows']==rows and r['cases']==168 and r['deviations']==dev and not r['rejected'],'length grid')
        seen=bad=0
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
            got=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
            require(got==[[x[k] for k in ('index','code','alternative','length')] for x in q['results']],'length replay')
            for x in q['results']:
                f=d/('seq-%03d.s'%x['index']);require(sha(f)==x['sequence_sha256'],'sequence')
                row=rows[x['index']];n=1 if row['a']==row['b'] else 2
                require(len(T['instructions'](f.read_text()))==x['emitted']==n and x['code']==row['code'] and x['alternative']==0,'length')
                if name=='new-v276':require(sha(w/'old-v276'/q['profile']/f.name)==sha(f),'printer delta')
                bad+=x['length']!=n;seen+=1
        require(seen==168 and bad==dev,'length counts')
    print('PASS 72 baseline deviations, 168 exact current lengths',flush=True)
    tool='test-gcc-pdp6-native-reg-exec-v276.py'
    E=runpy.run_path(str(ROOT/'tools'/tool));r=report('exec-v276',tool,CC)
    require(r['printer_sha256']==reports['new-v276.json'] and r['planned_cells']==r['completed_cells']==14,'execution extent')
    pp=load(w/'new-v276.json');pos=neg=0;covered={}
    for g in r['rows']:
        d=w/'exec-v276'/g['cell'];group=[]
        pr=next(q for q in pp['profiles'] if q['profile']==g['profile'])
        for i in g['indices']:
            f=w/'new-v276'/g['profile']/('seq-%03d.s'%i)
            x=next(x for x in pr['results'] if x['index']==i)
            require(sha(f)==x['sequence_sha256'],'sequence')
            group.append((rows[i],f.read_text()))
        text,n=E['harness'](group,g['negative'])
        require(text==(d/'oracle.s').read_text() and g['checks']==n and sha(d/'oracle.s')==g['source_sha256'],'execution oracle')
        objs=[d/'0.dobj',d/'1.dobj'];require([sha(f) for f in objs]==g['objects'],'objects')
        addr,link=C['replay'](objs,{},d,(),False)
        require(all(g[k]==v for k,v in link.items()),'link')
        logs=guest(None,d,addr,None,(1,1) if g['negative'] else (0,0),True)
        require(all(g[k]==v for k,v in logs.items()),'model logs')
        if g['negative']:neg+=2
        else:
            pos+=2*n
            covered.setdefault(g['profile'],[]).extend(g['indices'])
    require(set(covered)=={'pdp6-71','pdp6-72'} and all(sorted(v)==list(range(42)) for v in covered.values()),'coverage')
    require(pos==1176==r['positive_checks'] and neg==4==r['negative_runs'],'execution counts')
    print('PASS 28 model outcomes, 1176 positive checks',flush=True)
    anchor=M/'PDP6-GCC-ANNOTATED-REBIND-20261207-V261.json'
    require(sha(anchor)==p['manifests'][anchor.name],'historical corpus')
    ann=load(anchor);aw=Path(p['private_work'])/'annotated-v261'
    hits=[]
    for q in ann['rows']:
        f=aw/q['cell']/'oracle.s';require(sha(f)==q['assembly_sha256'],'historical annotation')
        if re.search(r'\bnative_(?:qi|hi)_reg_(?:load|store)\b',f.read_text()):hits.append(q['cell'])
    require(len(ann['rows'])==924 and not hits,'historical selection')
    print('PASS 924 historical annotations, no selected root; no natural rebind claimed',flush=True)
    prevbuild=base/'build-v275/gcc';norm=lambda s:re.sub(r'pdp10\.md:[0-9]+','pdp10.md:N',s)
    ga={f.name:sha(f) for f in prevbuild.glob('insn-*.c')};gb={f.name:sha(f) for f in build.glob('insn-*.c')}
    require(set(ga)==set(gb),'generated file extent')
    changed=[k for k in sorted(ga) if ga[k]!=gb[k]]
    require(set(changed)<=set(('insn-attrtab.c','insn-extract.c','insn-output.c')),'generated files')
    for n in ('insn-extract.c','insn-output.c'):
        require(norm((prevbuild/n).read_text())==norm((build/n).read_text()),'generated body identity')
    labels='    case 75:\n    case 74:\n    case 73:\n    case 72:\n'
    oldattr=(prevbuild/'insn-attrtab.c').read_text();newattr=(build/'insn-attrtab.c').read_text()
    addition='\n'+labels+'      extract_constrain_insn_cached (insn);\n      return REGNO (operands[0]) == REGNO (operands[1]) ? 1 : 2;\n'
    require(oldattr.count(labels)==1 and newattr.count(addition)==1 and oldattr.replace(labels,'')==newattr.replace(addition,''),'attribute table delta')
    require(sha(prevbuild/'insn-codes.h')==sha(build/'insn-codes.h'),'code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v276'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](prevbuild/'cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625,'compiled table extent')
    for u,v in zip(x,y):
        require({**u,'name':norm(u['name'])}=={**v,'name':norm(v['name'])},'compiled row '+str(u['code']))
    inventory=M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json'
    require(sha(inventory)==old['original_dynamic_inventory_sha256'],'inventory')
    selected=[r for r in load(inventory)['dynamic_roots'] if r['code'] in (72,73,74,75) and r['status']=='context-review-required']
    require([r['id'] for r in selected]==['define_insn:*native_qi_reg_load','define_insn:*native_qi_reg_store','define_insn:*native_hi_reg_load','define_insn:*native_hi_reg_store'],'root ids')
    reviews=old['bounded_dynamic_reviews']+[dict(original_code=r['code'],original_id=r['id'],current_code=r['code'],
                    original_body_sha256=r['generated_body_sha256'],status='reviewed-bounded-v276',
                    supported_scope='local register masks QI9 HI16/18, tied and disjoint AC0/1/14, length and executed results',
                    residual=['natural producer reachability, actual allocation context and full rebind',
                              'per-context timing; conservative RTL cost includes possible copy'],global_qualification_complete=False) for r in selected]
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['retained_md_sha256'],'retained target profiles')
    result=dict(schema='gcc-pdp6-native-reg-bounded-v276',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,generated=gb,compiled_table_rows=625,generated_changes=changed,
                retained_profile_states=64,retained_md_sha256=sha(mdfile),
                report_sha256=reports,scripts_sha256=scripts,strict_length_cases=168,old_length_deviations=72,
                positive_checks=1176,negative_runs=4,fresh_guest_runs=28,retained_guest_runs=0,
                historical_annotations_sha256=sha(anchor),historical_scanned=924,historical_selected=hits,
                original_dynamic_inventory_sha256=sha(inventory),original_dynamic_context_queue=121,
                bounded_dynamic_reviews=reviews,original_dynamic_context_not_yet_reviewed=112,
                original_dynamic_full_qualification_pending=True,semantic_groups_unreviewed=197,
                original_lowering_roots_pending=104,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS bounded v276: 4 new original context reviews, 112 not yet reviewed')
if __name__=='__main__':main()
