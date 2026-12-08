#!/usr/bin/env python3
"""Bind four original byte memory roots in a bounded domain; no global rebind."""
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
ANCHOR='3e398592e725dbcbfed3174465d277fc1b57545cbb1158afc98de7728fa0340f'
OLD='2a711f2893fb45125db2ffbd93cc0a4c609fa4124447408352c889e693b3cd9e'
CC='373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    parent=M/'PDP6-GCC-NATIVE-REG-BOUNDED-20261207-V276.json'
    require(sha(parent)==ANCHOR,'v276')
    old=load(parent);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v277';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v277/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    src={}
    for n in ('pdp10.c','pdp10-protos.h','pdp10.md'):
        key='pdp10-gcc/gcc/config/pdp10/'+n;b=w/('before-v277-'+n);f=ROOT.parent/key
        require(sha(b)!=sha(f),'source delta')
        if key in old['source_delta']:require(sha(b)==old['source_delta'][key]['new'],'source ancestry')
        src[key]=dict(old=sha(b),new=sha(f))
    c=(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c').read_text()
    i=c.index('/* A signed QI load may use MOVE/ASH')
    j=c.index('/* Return or output a single instruction to load a signed byte into a',i)
    require(c[:i]+c[j:]==(w/'before-v277-pdp10.c').read_text(),'exact C delta')
    h=(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10-protos.h').read_text()
    require(h.replace('extern int\tpdp10_signed_qi_word_load_p PARAMS ((rtx mem));\n','')==(w/'before-v277-pdp10-protos.h').read_text(),'exact prototype delta')
    md=(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md').read_text()
    b=(w/'before-v277-pdp10.md').read_text()
    begin=b.index('(define_insn "*LDBEqi_sequence"')
    end=b.index('(define_insn "*LDBqi"',begin)
    predicate='((pdp10_scalar_mem_p (operands[1])\n\t || CONSTANT_ADDRESS_P (XEXP (operands[1], 0)))\n\t&& pdp10_pointer_alignment (XEXP (operands[1], 0)) >= UNITS_PER_WORD)'
    change='  [(set (attr "length")\n        (symbol_ref "pdp10_signed_qi_word_load_p (operands[1]) ? 2 : 3"))'
    require(md==b[:begin]+b[begin:end].replace(predicate,'(pdp10_signed_qi_word_load_p (operands[1]))').replace('  [(set_attr "length" "3")',change)+b[end:],'exact MD delta')
    reports={};scripts={}
    def report(name,tool,compiler):
        f=ROOT/'tools'/tool;r=load(w/(name+'.json'))
        require(r['cc1_sha256']==compiler and r['script_sha256']==sha(f) and not r['errors'],'report '+name)
        reports[name+'.json']=sha(w/(name+'.json'));scripts[tool]=sha(f)
        return r
    def files(d,r,pairs):
        for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))
    tool='test-gcc-pdp6-byte-memory-length-v277.py'
    T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
    for name,compiler,dev in (('old-v277',OLD,24),('new-v277',CC,0)):
        r=report(name,tool,compiler)
        require(r['rows']==rows and r['cases']==696 and r['deviations']==dev and r['rejected']==64,'length grid')
        seen=bad=0
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
            got=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
            require(got==[[x[k] for k in ('index','code','alternative','length')] for x in q['results']],'length replay')
            for x in q['results']:
                f=d/('seq-%03d.s'%x['index']);require(sha(f)==x['sequence_sha256'],'sequence')
                row=rows[x['index']];n=(2 if row['shape']=='constant' and row['start']==0 else 3) if row['code']==45 else 1
                require(len(T['instructions'](f.read_text()))==x['emitted']==n and x['code']==row['code'] and x['alternative']==(0 if row['shape']=='preinc' else 1),'length')
                if name=='new-v277':require(sha(w/'old-v277'/q['profile']/f.name)==sha(f),'printer delta')
                bad+=x['length']!=n;seen+=1
        require(seen==696 and bad==dev,'length counts')
    for q,r in zip(load(w/'old-v277.json')['profiles'],load(w/'new-v277.json')['profiles']):
        require(q['rejected']==r['rejected'] and len(q['rejected'])==16,'rejection identity')
    print('PASS 24 baseline deviations, 696 exact current lengths, 64 retained rejects',flush=True)
    tool='test-gcc-pdp6-byte-memory-exec-v277.py'
    E=runpy.run_path(str(ROOT/'tools'/tool));r=report('exec-v277',tool,CC)
    require(r['printer_sha256']==reports['new-v277.json'] and r['planned_cells']==r['completed_cells']==10,'execution extent')
    pp=load(w/'new-v277.json');pos=neg=0;covered={}
    for g in r['rows']:
        d=w/'exec-v277'/g['cell'];group=[]
        pr=next(q for q in pp['profiles'] if q['profile']==g['profile'])
        for i in g['indices']:
            f=w/'new-v277'/g['profile']/('seq-%03d.s'%i)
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
    require(set(covered)=={'pdp6-71','pdp6-72'} and all(len(v)==40 and len(set(v))==40 for v in covered.values()),'coverage')
    for pr,v in covered.items():
        require({rows[i]['code'] for i in v}=={42,45,46,48},'root coverage')
        require({rows[i]['shape'] for i in v}=={'reg','slot','indirect','preinc','constant'},'address coverage')
    require(pos==1792==r['positive_checks'] and neg==4==r['negative_runs'],'execution counts')
    print('PASS 20 model outcomes, 1792 positive checks',flush=True)
    tool='audit-gcc-pdp6-byte-natural-context-v277.py'
    N=runpy.run_path(str(ROOT/'tools'/tool))
    a0=report('natural-old-r3-v277',tool,OLD)
    a1=report('natural-new-v277',tool,CC)
    require(a0['rows']==a1['rows'] and len(a0['rows'])==24,'natural identity')
    for q in a0['rows']:
        srcfile=ROOT/'tests/semantic/regression'/(q['fixture']+'.c')
        require(sha(srcfile)==q['source_sha256'],'natural source')
        for d in ('natural-old-r3-v277','natural-new-v277'):
            f=w/d/q['cell']/'oracle.s'
            require(sha(f)==q['assembly_sha256'] and N['scan'](f.read_text())==q['rows'],'natural annotation')
    r=report('trace-old-v277','audit-gcc-pdp6-byte-natural-trace-v277.py',OLD)
    require(r['context_sha256']==reports['natural-old-r3-v277.json'] and len(r['rows'])==24 and r['cases']==272 and r['deviations']==0,'trace extent')
    seen=0
    bycell={q['cell']:q for q in a0['rows']}
    for q in r['rows']:
        d=w/'trace-old-v277'/q['cell'];p0=bycell[q['cell']]
        require(q['source_sha256']==p0['source_sha256'] and q['assembly_sha256']==p0['assembly_sha256'],'trace identity')
        files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('oracle.s','assembly_sha256')])
        text=(d/'oracle.s').read_bytes();start=None;actual=[]
        for line in (d/'gdb.log').read_text().splitlines():
            if line.startswith('START '):require(start is None,'unclosed trace');start=list(map(int,line.split()[1:]))
            if line.startswith('END '):
                e=list(map(int,line.split()[1:]));require(start and start[:2]==e[:2],'trace pair')
                inst=[l.split(';',1)[0].strip() for l in text[start[2]:e[2]].decode().splitlines() if re.match(r'^\s*[A-Za-z][A-Za-z0-9]*\s',l)]
                actual.append(dict(uid=start[0],code=start[1],length=start[3],emitted=len(inst),instructions=inst))
                start=None
        require(start is None and actual==q['rows'] and all(x['length']==x['emitted'] for x in actual),'trace replay')
        seen+=len(actual)
    require(seen==272,'trace count')
    print('PASS 24 exact natural outputs, 272 baseline actual printer calls',flush=True)
    prevbuild=base/'build-v276/gcc';norm=lambda s:re.sub(r'pdp10\.md:[0-9]+','pdp10.md:N',s)
    ga={f.name:sha(f) for f in prevbuild.glob('insn-*.c')};gb={f.name:sha(f) for f in build.glob('insn-*.c')}
    require(set(ga)==set(gb),'generated file extent')
    changed=[k for k in sorted(ga) if ga[k]!=gb[k]]
    require(set(changed)<=set(('insn-attrtab.c','insn-extract.c','insn-output.c')),'generated files')
    require(norm((prevbuild/'insn-extract.c').read_text())==norm((build/'insn-extract.c').read_text()),'generated extraction identity')
    oldattr=(prevbuild/'insn-attrtab.c').read_text();newattr=(build/'insn-attrtab.c').read_text()
    require('return pdp10_signed_qi_word_load_p (operands[1]) ? 2 : 3;' in newattr,'signed byte attribute')
    require(sha(prevbuild/'insn-codes.h')==sha(build/'insn-codes.h'),'code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v277'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](prevbuild/'cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625,'compiled table extent')
    for u,v in zip(x,y):
        require({**u,'name':norm(u['name'])}=={**v,'name':norm(v['name'])},'compiled row '+str(u['code']))
    inventory=M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json'
    require(sha(inventory)==old['original_dynamic_inventory_sha256'],'inventory')
    selected=[r for r in load(inventory)['dynamic_roots'] if r['code'] in (42,45,46,48) and r['status']=='context-review-required']
    require([r['id'] for r in selected]==['define_insn:*LDBzqi','define_insn:*LDBEqi_sequence','define_insn:*LDBqi','define_insn:*DPBqi'],'root ids')
    reviews=old['bounded_dynamic_reviews']+[dict(original_code=r['code'],original_id=r['id'],current_code=r['code'],
                    original_body_sha256=r['generated_body_sha256'],status='reviewed-bounded-v277',
                    supported_scope='ordinary native QI9 byte pointers, register/core slot/PRE_INC/constant, strict lengths and executed results; selected natural output trace',
                    residual=['metadata-dependent field reconstruction and history-dependent store contexts',
                              'ordered memory requests, per-context timing and full producer rebind'],global_qualification_complete=False) for r in selected]
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['retained_md_sha256'],'retained target profiles')
    result=dict(schema='gcc-pdp6-byte-memory-bounded-v277',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,generated=gb,compiled_table_rows=625,generated_changes=changed,
                retained_profile_states=64,retained_md_sha256=sha(mdfile),
                report_sha256=reports,scripts_sha256=scripts,strict_length_cases=696,old_length_deviations=24,rejected=64,
                positive_checks=1792,negative_runs=4,fresh_guest_runs=20,retained_guest_runs=0,
                natural_output_cells=24,natural_printer_calls=272,
                original_dynamic_inventory_sha256=sha(inventory),original_dynamic_context_queue=121,
                bounded_dynamic_reviews=reviews,original_dynamic_context_not_yet_reviewed=108,
                original_dynamic_full_qualification_pending=True,semantic_groups_unreviewed=197,
                original_lowering_roots_pending=104,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS bounded v277: 4 new original context reviews, 108 not yet reviewed')
if __name__=='__main__':main()
