#!/usr/bin/env python3
"""Bind only the v266 repair slice and retained diagnostic matrices.

A current compiler identity is not a global qualification. This
audit replays retained link/guest evidence, not the simulator itself.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,O,guest=S['C'],S['O'],S['guest']
ANCHOR='f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15'
PARENT=M/'PDP6-GCC-SUBREG-REPAIR-BOUNDED-20261207-V265.json'
V265='0ee90e7e77b9c5fbf9bc4bd20430fbad2486b08a09b8b07afde049b19ff4dc9e'
R1='6f04dc39ab2872a67ad1cac5653203dc8e3ee58eb8c13bb8ee2516b49131ca54'
R2='dd57456ccbb8f5741df32fc93606cea3fbbbf2dbfed670626d385162c38ba551'
CC='c384fda5d8c4d3bd91a8180c624727877b98f5bb4618ac26949188e1f55ead7d'
REPORTS={
 'other-v266':('test-gcc-pdp6-subreg-other-modes-v266.py',V265),
 'pressure-v266':('test-gcc-pdp6-subreg-pressure-v266.py',V265),
 'pressure-r2-v266':('test-gcc-pdp6-subreg-pressure-r2-v266.py',V265),
 'other-repair-v266':('test-gcc-pdp6-subreg-other-repair-v266.py',R1),
 'other-expand-v266':('test-gcc-pdp6-subreg-other-expand-v266.py',R1),
 'other-expand-r2-v266':('test-gcc-pdp6-subreg-other-expand-r2-v266.py',R2),
 'other-expand-r3-v266':('test-gcc-pdp6-subreg-other-expand-r2-v266.py',CC),
 'spill-fields-v266':('test-gcc-pdp6-spilled-word-fields-v266.py',CC),
 'spill-fields-r2-v266':('test-gcc-pdp6-spilled-word-fields-r2-v266.py',CC),
 'reprint-v266':('audit-gcc-pdp6-subreg-reprint-v266.py',CC),
 'reprint-r2-v266':('audit-gcc-pdp6-subreg-reprint-r2-v266.py',CC),
 'pressure-rebind-v266':('test-gcc-pdp6-subreg-pressure-rebind-v266.py',CC),
 'md-v266':('inventory-gcc-pdp6-md-v122.py',CC)}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'parent')
    old=load(PARENT);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    require(sha(S['T']['PARENT'])==old['qualified_compiler_sha256'] or p['cc1_sha256']==old['qualified_compiler_sha256'],'qualified ancestry')
    for folder,h in ((base/'prefix-v265',V265),(w/'prefix-v266',R1),(w/'prefix-r2-v266',R2),(w/'prefix-r3-v266',CC)):
        require(sha(folder/S['LIB'])==h,'compiler identity '+str(folder))
    prefix=w/'prefix-r3-v266';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-r3-v266/gcc'
    require(sha(build/'cc1')==CC,'build identity')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    src={}
    gcc=ROOT.parent/'pdp10-gcc/gcc'
    for n in ('config/pdp10/pdp10.c','config/pdp10/pdp10.h','config/pdp10/pdp10.md','reload1.c'):
        f=gcc/n;b=w/('before-v266-'+f.name);k=str(f.relative_to(ROOT.parent))
        h=old['source_delta'].get(k,{}).get('new',p['source_sha256'].get(k))
        if h:require(sha(b)==h,'old source '+n)
        require(sha(b)!=sha(f),'source delta '+n)
        src[k]=dict(old=sha(b),new=sha(f))
    for k,h in old['source_delta'].items():
        if k not in src:require(sha(ROOT.parent/k)==h['new'],'unchanged v265 source '+k)
    rr={};scripts={}
    for n,(tool,compiler) in REPORTS.items():
        r=load(w/(n+'.json'));f=ROOT/'tools'/tool
        require(r['cc1_sha256']==compiler,'report compiler '+n)
        if n!='md-v266':
            require(r['script_sha256']==sha(f),'script '+n)
        rr[n]=r;scripts[tool]=sha(f)
    require(len(rr['pressure-v266']['results'])==16 and all(g['status']=='guest-fail' for g in rr['pressure-v266']['results']),'invalid fixture diagnostic')
    require(rr['other-expand-v266']['completed_cells']==12 and len(rr['other-expand-v266']['errors'])==4,'first candidate diagnostic')
    for arch in ('base','pdp6'):
        for bits in (71,72):
            name='%s-%d-O0'%(arch,bits);log=(w/'other-expand-v266'/name/'gdb.log').read_text()
            require('Internal compiler error in extract_insn' in log and 'DONE 6' in log,'ICE evidence '+name)
    require(rr['other-expand-r2-v266']['completed_cells']==16 and sum(g['status']=='guest-fail' for g in rr['other-expand-r2-v266']['results'])==4,'second candidate diagnostic')
    require(rr['spill-fields-v266']['completed_guests']==0 and len(rr['spill-fields-v266']['errors'])==4,'unlinked insn harness diagnostic')
    require(len(rr['reprint-v266']['errors'])==8 and not rr['reprint-v266']['rows'],'dictionary ordering diagnostic')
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
    def strict(name,expected_cases,expected_cells,old_failure=False):
        r=rr[name];tool=REPORTS[name][0];T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
        require(r['rows']==rows and r['completed_guests']==r['planned_guests']==expected_cells and not r['errors'],'strict domain '+name)
        require(len(r['profiles'])==4,'profiles')
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
            require(q['accepted']==len(rows) and not q['rejects'],'recognizer extent')
            for i,h in q['sequences'].items():require(sha(d/('seq-%03d.s'%int(i)))==h,'sequence')
        require(4*len(rows)==expected_cases,'strict count')
        bad=Counter();pos=0;neg=0
        for g in r['guests']:
            d=w/name/g['cell'];pr=g['profile'];group=[(rows[i],(w/name/pr/('seq-%03d.s'%i)).read_text()) for i in g['rows']]
            text,n=T['harness'](group,g['negative']);require(text==(d/'oracle.s').read_text() and g['checks']==n,'guest oracle')
            files(d,g,[('oracle.s','source_sha256')]);objs=[d/'0.dobj',d/'1.dobj']
            require([sha(f) for f in objs]==g['objects'],'objects')
            want=(1,1) if g['negative'] else (0,0)
            if old_failure and not g['negative']:
                c,seq=group[0];width={'QI':9,'HI':18,'SI':36}[c['mode']];mask=(1<<width)-1
                word=c['b']+(c['off']//4 if c['inner']=='DI' else 0)
                m=re.fullmatch(r'move ([0-7]+),([0-7]+)',seq.strip())
                require(m is not None and tuple(int(x,8) for x in m.groups())==(c['a'],word),'old physical MOVE')
                for i,v in enumerate(T['vectors'](c),1):
                    if v['before'][word]&mask!=v['after'][c['a']]:
                        want=(1,i);break
                if want!=(0,0):bad[(c['inner'],c['mode'],c['off'])]+=1
            require(g['status']==('guest-fail' if old_failure and not g['negative'] and want!=(0,0) else 'pass'),'result classification')
            replay(d,g,objs,{},want)
            if g['negative']:neg+=2
            elif want==(0,0):pos+=2*n
        return pos,neg,bad
    pos,neg,bad=strict('other-v266',320,162,True)
    require(pos==980 and neg==4 and len(bad)==9 and set(bad.values())=={10},'old failure extent')
    print('PASS 90 old wrong-result cells, 70 passing cells, two negatives',flush=True)
    regpos,regneg,_=strict('other-repair-v266',1040,106)
    mempos,memneg,_=strict('spill-fields-r2-v266',720,38)
    require((regpos,regneg,mempos,memneg)==(7280,4,5040,4),'new strict checks')
    reprint=rr['reprint-r2-v266']
    require(not reprint['errors'] and reprint['strict_cases']==1504 and len(reprint['rows'])==8,'reprint extent')
    for row in reprint['rows']:
        tag=row['family'];name=row['profile'];d=w/'reprint-r2-v266'/(tag+'-'+name)
        prior=load(base/'strict-v265.json') if tag=='si' else rr['other-repair-v266']
        q=next(r for r in prior['profiles'] if r['profile']==name)
        require(row['sequences']==q['sequences'],'reprint identities')
        files(d,row,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
        for i,h in row['sequences'].items():require(sha(d/('seq-%03d.s'%int(i)))==h,'reprint bytes')
    print('PASS 1504 reprinted strict cases, 720 new reload cases',flush=True)
    def injection(name,oldname=None,pressure=False):
        r=rr[name];T=runpy.run_path(str(ROOT/'tools'/REPORTS[name][0]));rows=T['cases']()
        text,checks=T['source'](rows)
        require(r['rows']==rows and r['completed_cells']==r['planned_cells']==16 and not r['errors'],'injection grid')
        oldrows={q['cell']:q for q in rr[oldname]['results']} if oldname else {}
        reused=0;spills=[]
        for q in r['results']:
            name0=q['cell'];arch,bits,opt=name0.split('-');d=w/name/name0
            require(q['status']=='pass' and q['checks']==checks and len(q['injections'])==len(rows),'injection result')
            require(text==(d/'oracle.c').read_text() and T['script'](rows,arch,int(bits),opt)==(d/'probe.gdb').read_text(),'injected source')
            files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'injection objects')
            replay(d,q,objs,arcs(bits,arch),(0,0))
            if q.get('reused'):
                before=oldrows[name0]
                require(before['status']=='pass' and all(q[k]==before[k] for k in ('assembly_sha256','objects','image_sha256','map_sha256','aap_log_sha256','simh_log_sha256')),'reused image')
                reused+=1
            if pressure:
                asm=(d/'oracle.s').read_text()
                for i in range(len(rows)):
                    b=asm.split('probe_%d:'%i,1)[1].split('\n\t.globl',1)[0]
                    for op,mem in (('move','pressure_in'),('movem','pressure_out')):
                        offsets=re.findall(r'^\s*'+op+r'\s+[0-7]+,'+mem+r'(?:\+([0-7]+))?$',b,re.M)
                        require(sorted(int(x or '0',8) for x in offsets)==list(range(20)),'pressure live inputs')
                    spills.append(len(re.findall(r'^\s*movem\s+[0-7]+,[0-7]*\(01[67]\)',b,re.M)))
        return dict(cells=16,injections=16*len(rows),checks=32*checks,reused_cells=reused,fresh_guest_runs=2*(16-reused),spills=spills)
    inject=injection('other-expand-r3-v266','other-expand-r2-v266')
    pressure=injection('pressure-rebind-v266','pressure-r2-v266',True)
    require(inject['injections']==1008 and inject['checks']==14112 and inject['reused_cells']==12,'expansion counts')
    require(pressure['injections']==448 and pressure['checks']==6272 and len(pressure['spills'])==448 and min(pressure['spills'])>=8,'pressure extent')
    print('PASS 1008 field injections, 448 pressure injections',flush=True)
    md=rr['md-v266'];oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V265.json')
    require(md['actual_cc1_states']==oldmd['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'profile identity')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    defs=lambda m:{g['code']:(r,g) for r in m['definitions'] for g in r.get('generated',[])}
    om,nm=defs(oldmd),defs(md);require(len(om)==580 and len(nm)==625,'inventory extent')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v266'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-v265/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==580 and len(y)==625,'compiled table')
    mapping=[]
    for u in x:
        i=u['code'];j=i if i<451 else i+45;v=y[j]
        a0,b0=om[i][0],nm[j][0]
        u0={k:q for k,q in u.items() if k not in ('code','name')}
        v0={k:q for k,q in v.items() if k not in ('code','name')}
        if u0['output_function']==['output_%d'%i] and v0['output_function']==['output_%d'%j]:
            v0['output_function']=u0['output_function']
        require(u0==v0 and a0['sha256']==b0['sha256'],'existing code identity '+str(i))
        mapping.append(dict(old_code=i,new_code=j,old_id=a0['id'],new_id=b0['id']))
    newcodes=list(range(451,496));require(set(nm)-{r['new_code'] for r in mapping}==set(newcodes),'new codes')
    print('PASS 625 compiled rows; 580 mapped, 45 added',flush=True)
    result=dict(schema='gcc-pdp6-subreg-spill-bounded-v266',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=V265,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,compiled_row_mapping=mapping,new_insn_codes=newcodes,profile_states=64,
                generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))},
                report_sha256={n+'.json':sha(w/(n+'.json')) for n in REPORTS},scripts_sha256=scripts,
                old_wrong_result_cells=90,old_wrong_result_guest_runs=180,old_failure_fields=[list(k)+[v] for k,v in sorted(bad.items())],
                strict_cases_reprinted=1504,strict_cases_new_memory=720,register_positive_checks=regpos,
                register_retained_guest_runs=212,previous_si_retained_guest_runs=64,
                memory_positive_checks=mempos,memory_guest_runs=76,
                expansion=inject,pressure={**pressure,'spills':None,'sp_relative_stores_range':[min(pressure['spills']),max(pressure['spills'])]},
                old_ice_reproduced=4,old_r2_wrong_cells=4,old_ice_and_wrong_results_repaired=True,
                physical_field_semantics_only=True,wide_arithmetic_semantics_requalified=False,
                other_consumer_forms_pending=True,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v266 repair; no global rebind')
if __name__=='__main__':main()
