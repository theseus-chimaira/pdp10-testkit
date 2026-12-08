#!/usr/bin/env python3
"""Bind the v265 bounded repair to actual compiler, MD and guest evidence.

Do not globally rebind earlier semantic or timing claims. Only the
explicitly revalidated dependency slice is current for this candidate.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
E=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-expand-r2-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,O,guest=S['C'],S['O'],S['guest']
CC='0ee90e7e77b9c5fbf9bc4bd20430fbad2486b08a09b8b07afde049b19ff4dc9e'
ANCHOR='51975eadc95774b120f5b8a8870303f2e272390b330223bdfd4d7168944b08d5'
PARENT=M/'PDP6-GCC-LOADHI-SUBREG-REVIEW-20261207-V264.json'
SOURCES=('simplify-rtx.c','recog.c','final.c','config/pdp10/pdp10.h',
         'config/pdp10/pdp10.c','config/pdp10/pdp10-protos.h',
         'config/pdp10/pdp10.md')
NATURAL={
 'gcc-pdp6-subreg-fields-v264':'subreg-fields-v264',
 'gcc-pdp6-halfword-signed-pointer-v262':'gcc-pdp6-halfword-signed-pointer-v262-r3-v262',
 'gcc-pdp6-narrow-pointer-v260':'gcc-pdp6-narrow-pointer-v260-r3-v262',
 'gcc-native-narrow-index-v61a':'gcc-native-narrow-index-v61a-r3-v262'}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v264 parent')
    old=load(PARENT);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    require(sha(S['T']['PARENT'])==old['qualified_parent_sha256'],'v261 ancestry')
    prefix=w/'prefix-v265';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v265/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==old['cc1_sha256'],'compiler identities')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    source={}
    for n in SOURCES:
        f=ROOT.parent/'pdp10-gcc/gcc'/n;b=w/('before-v265-'+f.name)
        prevhash=sha(b);curhash=sha(f)
        require(prevhash!=curhash,'source delta '+n)
        if n=='config/pdp10/pdp10.c':
            v262=load(base/'partial-v262.json')
            require(prevhash==v262['candidate_source_sha256'],'old target source')
        else:
            k=str(f.relative_to(ROOT.parent))
            if k in p['source_sha256']:require(prevhash==p['source_sha256'][k],'old source '+n)
        source[str(f.relative_to(ROOT.parent))]=dict(old=prevhash,new=curhash)
    md=load(w/'md-v265.json');oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V260.json')
    require(md['cc1_sha256']==CC and md['actual_cc1_states']==oldmd['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'MD profiles')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    defs=lambda m:{g['code']:(r,g) for r in m['definitions'] for g in r.get('generated',[])}
    om,nm=defs(oldmd),defs(md);require(len(om)==563 and len(nm)==580,'inventory extent')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    text=decoder.read_text()
    require(text.count('size==563*40 and opsize%24==0')==1 and text.count('range(563):')==1,'retained decoder structure')
    text=text.replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v265'};exec(compile(text,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-r3-v262/gcc/cc1');y,_=ns['decode'](build/'cc1')
    require(len(x)==563 and len(y)==580,'compiled table extent')
    for table,d in ((x,om),(y,nm)):
        for r in table:
            g=d[r['code']][1]
            require(r['name']==g['name'] and r['alternatives']==g['alternatives'] and r['format']==g['output_format'] and len(r['operands'])==g['operands'] and r['duplicates']==g['duplicates'],'compiled row shape')
    mapping=[];table_changed=[];definition_changed=[]
    for u in x:
        i=u['code'];j=i if i<434 else i+17;v=y[j]
        a0,b0=om[i][0],nm[j][0]
        u0={k:q for k,q in u.items() if k not in ('code','name')}
        v0={k:q for k,q in v.items() if k not in ('code','name')}
        if i in range(551,555):
            require(u0['output_function']==['output_%d'%i] and v0['output_function']==['output_%d'%j],'generated function rename')
            v0['output_function']=u0['output_function']
        if u0!=v0:table_changed.append(i)
        if a0['sha256']!=b0['sha256']:definition_changed.append(i)
        mapping.append(dict(old_code=i,new_code=j,old_id=a0['id'],new_id=b0['id'],definition_identical=a0['sha256']==b0['sha256'],table_identical=u0==v0))
    require(table_changed==[208,424,427,428] and set(definition_changed)=={208,424,427,428,437,438},'exact MD delta')
    newcodes=list(range(434,451))
    require(set(nm)-{r['new_code'] for r in mapping}==set(newcodes),'new codes')
    print('PASS 580 compiled rows; 64 profiles',flush=True)
    reports={'md-v265.json':'inventory-gcc-pdp6-md-v122.py',
             'strict-v265.json':'test-gcc-pdp6-subreg-repair-v265.py',
             'expand-r2-v265.json':'test-gcc-pdp6-subreg-expand-r2-v265.py'}
    reports.update({n+'-v265.json':'test-gcc-pdp6-subreg-natural-v265.py' for n in NATURAL})
    rr={}
    for n,s in reports.items():
        r=load(w/n);require(r['cc1_sha256']==CC,'report compiler '+n)
        if n!='md-v265.json':
            require(r['script_sha256']==sha(ROOT/'tools'/s) and not r['errors'],'report binding '+n)
        rr[n]=r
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
    strict=rr['strict-v265.json'];rows=S['cases']()
    require(strict['rows']==rows and len(rows)==116 and strict['planned_guests']==strict['completed_guests']==32,'strict domain')
    names=set();codes=set()
    for r in strict['profiles']:
        name=r['profile'];arch,bits=name.split('-');d=w/'strict-v265'/name
        files(d,r,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
        require((d/'probe.gdb').read_text()==S['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
        require(r['accepted']==116 and not r['rejects'],'strict coverage')
        for i,simp,pred in r['simplify']:
            c=rows[int(i)];low=c['off']==(2 if c['mode']=='HI' else 3)
            require(simp==str(low) and pred==str(int(low)),'high alias guard')
        for i,code,alt in r['recognized']:
            codes.add(code);require(0<=alt<y[code]['alternatives'],'strict alternative')
        for k,h in r['sequences'].items():require(sha(d/('seq-%03d.s'%int(k)))==h,'sequence')
        names.add(name)
    require(names=={'base-71','base-72','pdp6-71','pdp6-72'} and set(newcodes)<=codes,'new code coverage')
    for r in strict['guests']:
        d=w/'strict-v265'/r['cell'];name=r['profile']
        group=[(rows[i],(w/'strict-v265'/name/('seq-%03d.s'%i)).read_text()) for i in r['rows']]
        src,n=S['harness'](group,r['negative'])
        require((d/'oracle.s').read_text()==src and r['checks']==n and r['status']=='pass','strict oracle')
        files(d,r,[('oracle.s','source_sha256')]);objs=[d/'0.dobj',d/'1.dobj']
        require([sha(f) for f in objs]==r['objects'],'strict objects')
        replay(d,r,objs,{},(1,1) if r['negative'] else (0,0))
    pos=2*sum(r['checks'] for r in strict['guests'] if not r['negative'])
    neg=2*sum(r['negative'] for r in strict['guests'])
    require((pos,neg)==(3248,4),'strict counts')
    print('PASS strict',pos,flush=True)
    expand=rr['expand-r2-v265.json'];erows=E['cases']();src,checks=E['source'](erows)
    require(expand['rows']==erows and len(erows)==28 and expand['planned_cells']==expand['completed_cells']==16,'expand domain')
    for r in expand['results']:
        name=r['cell'];arch,bits,opt=name.split('-');d=w/'expand-r2-v265'/name
        require(r['status']=='pass' and r['checks']==checks and len(r['injections'])==28,'expand status')
        require((d/'oracle.c').read_text()==src and (d/'probe.gdb').read_text()==E['script'](erows,arch,int(bits),opt),'injection oracle')
        files(d,r,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
        objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==r['objects'],'injection objects')
        replay(d,r,objs,arcs(bits,arch),(0,0))
    require(checks*32==6272,'expansion counts')
    print('PASS expansion 448 injections',flush=True)
    for name,oldname in NATURAL.items():
        r=rr[name+'-v265.json'];before=load(base/(oldname+'.json'));prior={q['cell']:q for q in before['rows']}
        require(r['completed_cells']==16 and r['guest_runs']==32 and not r['wrong_result_cells'] and r['fixture_sha256']==before['fixture_sha256'],'natural domain')
        for q in r['rows']:
            d=w/(name+'-v265')/q['cell'];oldq=prior[q['cell']]
            require(all(q[k]==oldq[k] for k in ('input_sha256','assembly_sha256','object_sha256','image_sha256','map_sha256')),'unchanged natural image')
            files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
            replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),(0,0))
    print('PASS 64 unchanged natural configurations',flush=True)
    result=dict(schema='gcc-pdp6-subreg-repair-bounded-v265',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=old['cc1_sha256'],qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=source,compiled_row_mapping=mapping,compiled_table_changed=table_changed,
                definition_changed=definition_changed,new_insn_codes=newcodes,profile_states=64,
                generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))},
                report_sha256={n:sha(w/n) for n in reports},
                scripts_sha256={s:sha(ROOT/'tools'/s) for s in sorted(set(reports.values())|{decoder.name,'test-gcc-pdp6-subreg-expand-v265.py'})},
                blocked_harness_sha256=sha(w/'expand-v265/blocked-harness.txt'),
                strict_printer_cases=464,strict_guest_runs=64,strict_positive_checks=pos,strict_negative_guest_runs=neg,
                expansion_cells=16,expansion_injections=448,expansion_guest_runs=32,expansion_positive_checks=6272,
                natural_cells=64,natural_guest_runs=128,natural_assembly_identical=64,
                prior_synthetic_wrong_result_repaired=True,other_intra_word_mode_pairs_reviewed=False,
                all_producer_reachability_proven=False,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v265 repair; no global rebind')
if __name__=='__main__':main()
