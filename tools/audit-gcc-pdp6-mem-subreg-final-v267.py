#!/usr/bin/env python3
"""Audit the bounded memory-SUBREG repair without replaying simulators."""
import argparse
import json
from pathlib import Path
import runpy
import re

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,O,guest=S['C'],S['O'],S['guest']
ANCHOR='ff2b2a39681e1237c492ce3f0fb105ef820895dda6f6feba4d7a5959130fe729'
PARENT=M/'PDP6-GCC-SUBREG-SPILL-BOUNDED-20261207-V266.json'
OLD='c384fda5d8c4d3bd91a8180c624727877b98f5bb4618ac26949188e1f55ead7d'
R1='e629f16e06a159502a02cd89fc8fb1813d8a8dbf7a5e4b67e6778f3ad26a9000'
R2='ef9fc02c5306a27e93142480368cf3a3a8e611c5f5b946c8d0d965c6c5c79ce4'
CC='b33f4149d2bc367a1e4bfc7ae505a163db8c90c161c9d2cecf590c389a3920d2'
NATURAL=('gcc-pdp6-subreg-fields-v264','gcc-pdp6-halfword-signed-pointer-v262',
         'gcc-pdp6-narrow-pointer-v260','gcc-native-narrow-index-v61a',
         'gcc-pdp6-packed-volatile-pair-v196','gcc-pdp6-packed-wide-field-v203')
REPORTS={}
def report(name,tool,cc):
    REPORTS[name]=(tool+'.py',cc)
for kind,tool,versions in (
        ('shape','test-gcc-pdp6-mem-subreg-shape-v267',(('old',OLD),('new',R1),('r2',R2),('r3',CC))),
        ('lowpart','test-gcc-pdp6-mem-lowpart-shape-v267',(('old',R1),('r2',R2),('r3',CC))),
        ('extract','test-gcc-pdp6-extract-subreg-fixup-v267',(('old',OLD),('new',R1)))):
    for ver,cc in versions:report(kind+'-'+ver+'-v267',tool,cc)
report('words-v267','test-gcc-pdp6-mem-subreg-words-v267',R1)
report('reprint-v267','audit-gcc-pdp6-mem-subreg-reprint-v267',CC)
report('md-v267','inventory-gcc-pdp6-md-v122',CC)
for k in ('moves','extends','extract'):
    report('expand-'+k+'-v267','test-gcc-pdp6-mem-subreg-expand-v267',R1)
    report('expand-'+k+'-r3-v267','test-gcc-pdp6-mem-subreg-expand-rebind-v267',CC)
report('scalar-writes-v267','test-gcc-pdp6-mem-subreg-scalar-writes-v267',R2)
report('scalar-writes-r3-v267','test-gcc-pdp6-mem-subreg-scalar-writes-v267',CC)
for n in NATURAL:
    for ver,cc in (('',R1),('-r2',R2),('-r3',CC)):
        report(n+ver+'-v267','test-gcc-pdp6-mem-subreg-natural'+ver+'-v267',cc)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'parent')
    old=load(PARENT);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    for folder,h in ((Path(old['candidate_prefix']),OLD),(w/'prefix-v267',R1),
                     (w/'prefix-r2-v267',R2),(w/'prefix-r3-v267',CC)):
        require(sha(folder/S['LIB'])==h,'compiler '+str(folder))
    prefix=w/'prefix-r3-v267';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-r3-v267/gcc'
    require(sha(build/'cc1')==CC,'build')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    src={};gcc=ROOT.parent/'pdp10-gcc/gcc'
    for n in ('simplify-rtx.c','reload1.c','emit-rtl.c','config/pdp10/pdp10.md'):
        f=gcc/n;b=w/('before-v267-'+f.name);k=str(f.relative_to(ROOT.parent))
        h=old['source_delta'].get(k,{}).get('new')
        if h:require(sha(b)==h,'source ancestry '+n)
        require(sha(b)!=sha(f),'source delta '+n)
        src[k]=dict(old=sha(b),new=sha(f))
    for k,h in old['source_delta'].items():
        if k not in src:require(sha(ROOT.parent/k)==h['new'],'unchanged v266 '+k)
    rr={};scripts={}
    for n,(tool,compiler) in REPORTS.items():
        r=load(w/(n+'.json'));f=ROOT/'tools'/tool
        require(r['cc1_sha256']==compiler,'report compiler '+n)
        if n!='md-v267':require(r['script_sha256']==sha(f) and not r['errors'],'report '+n)
        rr[n]=r;scripts[tool]=sha(f)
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
    for name in ('shape-old-v267','shape-new-v267','shape-r2-v267','shape-r3-v267',
                 'lowpart-old-v267','lowpart-r2-v267','lowpart-r3-v267'):
        r=rr[name];T=runpy.run_path(str(ROOT/'tools'/REPORTS[name][0]));rows=T['cases']()
        want_bad=144 if name=='shape-old-v267' else 64 if name=='lowpart-old-v267' else 0
        require(r['rows']==rows and r['cases']==4*len(rows) and r['deviations']==want_bad,'shape extent')
        bad=0
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](rows,arch,int(bits)) and sha(d/'seed.s')==sha(d/'plain.s'),'shape script')
            observed=[]
            for l in (d/'gdb.log').read_text().splitlines():
                if l.startswith('SHAPE '):
                    _,i,raw=l.split(' ',2);i=int(i);got=json.loads(raw);want=T['expected'](rows[i])
                    observed.append(dict(index=i,actual=got,expected=want,pass_shape=got==want))
            require(observed==q['results'] and len(observed)==len(rows),'shape replay')
            bad+=sum(not x['pass_shape'] for x in observed)
        require(bad==want_bad,'shape deviations')
    print('PASS 208 old shape deviations, 416 current shape cases',flush=True)
    def strict(name,expected_cases,expected_cells,bad_count):
        r=rr[name];T=runpy.run_path(str(ROOT/'tools'/REPORTS[name][0]));rows=T['cases']()
        require(r['rows']==rows and r['completed_guests']==r['planned_guests']==expected_cells and len(r['profiles'])==4,'strict grid')
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'strict script')
            require(q['accepted']==len(rows) and not q['rejects'],'recognizer')
            for i,h in q['sequences'].items():require(sha(d/('seq-%03d.s'%int(i)))==h,'sequence')
        require(4*len(rows)==expected_cases,'strict extent')
        bad=pos=neg=0
        for g in r['guests']:
            d=w/name/g['cell'];pr=g['profile'];group=[(rows[i],(w/name/pr/('seq-%03d.s'%i)).read_text()) for i in g['rows']]
            text,n=T['harness'](group,g['negative']);require(text==(d/'oracle.s').read_text() and g['checks']==n,'guest oracle')
            files(d,g,[('oracle.s','source_sha256')]);objs=[d/'0.dobj',d/'1.dobj']
            require([sha(f) for f in objs]==g['objects'],'strict objects')
            want=(1,1) if g['negative'] else (0,0)
            if name=='extract-old-v267' and not g['negative'] and group[0][0]['off']==0:
                want=(1,2);bad+=1
                require(g['status']=='guest-fail','old highpart')
            else:require(g['status']=='pass','strict outcome')
            replay(d,g,objs,{},want)
            if g['negative']:neg+=2
            elif want==(0,0):pos+=2*n
        require(bad==bad_count,'strict old failures')
        return pos,neg
    strict('extract-old-v267',32,18,8)
    ep,en=strict('extract-new-v267',32,18,0);wp,wn=strict('words-v267',288,18,0)
    require((ep,en,wp,wn)==(224,4,2016,4),'strict counts')
    r=rr['reprint-v267'];require(r['strict_cases']==320 and len(r['rows'])==8,'strict reprint')
    for row in r['rows']:
        tag=row['family'];name=row['profile'];d=w/'reprint-v267'/(tag+'-'+name)
        prior=rr['words-v267' if tag=='words' else 'extract-new-v267']
        q=next(r for r in prior['profiles'] if r['profile']==name)
        require(row['sequences']==q['sequences'],'reprint identities')
        files(d,row,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
        for i,h in row['sequences'].items():require(sha(d/('seq-%03d.s'%int(i)))==h,'reprint bytes')
    print('PASS 320 strict cases, 72 retained model runs',flush=True)
    def injection(name,oldname=None,failed=False):
        r=rr[name];T=runpy.run_path(str(ROOT/'tools'/REPORTS[name][0]));domain=r['domain']
        ops={'moves':('read','write','constant'),'extends':('zero','sign'),
             'extract':('extract',),'scalar-writes':('write','constant')}[domain]
        rows=[c for c in T['cases']() if c['op'] in ops];text,checks=T['source'](rows)
        require(r['rows']==rows and r['completed_cells']==r['planned_cells']==16,'injection grid')
        oldrows={q['cell']:q for q in rr[oldname]['results']} if oldname else {}
        reused=0
        for q in r['results']:
            name0=q['cell'];arch,bits,opt=name0.split('-');d=w/name/name0
            require(q['status']==('guest-fail' if failed else 'pass') and q['checks']==checks and len(q['injections'])==len(rows),'injection status')
            require(text==(d/'oracle.c').read_text() and T['script'](rows,arch,int(bits),opt)==(d/'probe.gdb').read_text(),'injection source')
            files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'injection objects')
            want=(1,62) if failed else (0,0)
            if failed:
                # The runner retained hashes from both logs on failure.
                require('movem 4,field_words' in (d/'oracle.s').read_text() or 'movem 0,field_words' in (d/'oracle.s').read_text() or re.search(r'movem [0-7]+,field_words', (d/'oracle.s').read_text()),'old scalar whole store')
            replay(d,q,objs,arcs(bits,arch),want)
            if q.get('reused'):
                prev=oldrows[name0]
                require(prev['status']=='pass' and all(q[k]==prev[k] for k in ('assembly_sha256','objects','image_sha256','map_sha256','aap_log_sha256','simh_log_sha256')),'reused image')
                reused+=1
        return dict(cells=16,injections=16*len(rows),checks=32*checks,reused_cells=reused,fresh_guest_runs=2*(16-reused))
    injection('scalar-writes-v267',failed=True)
    inject={k:injection('expand-'+k+'-r3-v267','expand-'+k+'-v267') for k in ('moves','extends','extract')}
    inject['scalar-writes']=injection('scalar-writes-r3-v267')
    require(sum(q['injections'] for q in inject.values())==2080,'injection count')
    print('PASS 2080 injections',flush=True)
    natural={};old_wrong=0
    for name in NATURAL:
        for ver in ('','-r2','-r3'):
            r=rr[name+ver+'-v267'];require(r['completed_cells']==16 and len(r['rows'])==16,'natural grid')
            if ver=='':old_wrong+=r['wrong_result_cells']
            else:require(not r['wrong_result_cells'],'natural success')
            for q in r['rows']:
                d=w/(name+ver+'-v267')/q['cell']
                files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
                require(q['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
                replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),tuple(q['expected']))
                if q.get('reused'):
                    prev=Path(q['reuse_source'])
                    for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                        require(sha(prev/f)==sha(d/f),'reused natural '+f)
        r=rr[name+'-r3-v267'];natural[name]=dict(cells=16,reused_cells=sum(q['reused'] for q in r['rows']))
    require(old_wrong==44,'intermediate natural wrong results')
    print('PASS 96 current natural cells, 44 intermediate wrong-result cells',flush=True)
    md=rr['md-v267'];oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V266.json')
    require(md['actual_cc1_states']==oldmd['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'profile identity')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    defs=lambda m:{g['code']:(r,g) for r in m['definitions'] for g in r.get('generated',[])}
    om,nm=defs(oldmd),defs(md);require(len(om)==len(nm)==625,'inventory')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v267'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-r3-v266/gcc/cc1');y,_=ns['decode'](cc)
    changed=[];mapping=[]
    require(len(x)==len(y)==625,'compiled table')
    for u,v in zip(x,y):
        i=u['code'];require(i==v['code'],'code identity')
        a0,b0=om[i][0],nm[i][0]
        require({k:q for k,q in u.items() if k!='name'}=={k:q for k,q in v.items() if k!='name'},'compiled row '+str(i))
        if a0['sha256']!=b0['sha256']:changed.append((i,a0['name']))
        mapping.append(dict(code=i,old_id=a0['id'],new_id=b0['id']))
    require({n for i,n in changed}=={'movqi','movhi'} and len(changed)==2,'MD definition delta '+str(changed))
    print('PASS 625 compiled rows, only two move definitions changed',flush=True)
    fresh=sum(q['fresh_guest_runs'] for q in inject.values())+2*sum(16-q['reused_cells'] for q in natural.values())
    retained=72+2*sum(q['reused_cells'] for q in inject.values())+2*sum(q['reused_cells'] for q in natural.values())
    result=dict(schema='gcc-pdp6-mem-subreg-bounded-v267',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,compiled_row_mapping=mapping,changed_definitions=changed,profile_states=64,
                generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))},
                report_sha256={n+'.json':sha(w/(n+'.json')) for n in REPORTS},scripts_sha256=scripts,
                old_simplify_shape_deviations=144,old_lowpart_shape_deviations=64,current_shape_cases=416,
                old_highpart_wrong_cells=8,old_scalar_write_wrong_cells=16,
                intermediate_natural_wrong_cells=44,strict_cases=320,strict_positive_checks=ep+wp,
                strict_negative_guest_runs=en+wn,injection=inject,natural=natural,
                fresh_guest_runs=fresh,retained_guest_runs=retained,
                prior_full_rebind_pending=True,other_subreg_consumers_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v267; fresh',fresh,'retained',retained)
if __name__=='__main__':main()
