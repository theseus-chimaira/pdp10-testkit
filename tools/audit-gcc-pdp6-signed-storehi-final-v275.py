#!/usr/bin/env python3
"""Bind signed-HI load/store lengths and execution to original G2 roots."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,O,guest=S['C'],S['O'],S['guest']
ANCHOR='74538496f940aced7267cbc3343bcebe8d5f6f093fe651d6fb0599054bd6631b'
OLD='dfe7116b37860c394727d50fe5361406ae7dd358f953c8858519ddf8dc52daae'
CC='806e8bf90c0ad5272c9f90928c8dec34eb4c1bb18f38a384eb2fcc165944d731'
NATURAL=('gcc-pdp6-halfword-signed-pointer-v262','gcc-pdp6-narrow-pointer-v260',
         'gcc-native-narrow-index-v61a')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    parent=M/'PDP6-GCC-LOADHI-LENGTH-BOUNDED-20261207-V274.json'
    require(sha(parent)==ANCHOR,'v274')
    old=load(parent);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v275';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v275/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    src={}
    for n in ('pdp10.c','pdp10.md','pdp10-protos.h'):
        k='pdp10-gcc/gcc/config/pdp10/'+n;b=w/('before-v275-'+n);f=ROOT.parent/k
        require(sha(b)==old['source_delta'][k]['new'] and sha(f)!=sha(b),'source ancestry '+n)
        src[k]=dict(old=sha(b),new=sha(f))
    c=(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c').read_text()
    b=(w/'before-v275-pdp10.c').read_text()
    start=c.index('/* Count the local signed-load and store paths.')
    end=c.index('const char *\npdp10_output_movhi (',start)
    require(c[:start]+c[end:]==b,'printer source identity')
    reports={};scripts={}
    def report(name,tool,compiler):
        f=ROOT/'tools'/tool;r=load(w/(name+'.json'))
        require(r['cc1_sha256']==compiler and r['script_sha256']==sha(f) and not r['errors'],'report '+name)
        reports[name+'.json']=sha(w/(name+'.json'));scripts[tool]=sha(f)
        return r
    def files(d,r,pairs):
        for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))
    tool='test-gcc-pdp6-signed-storehi-length-v275.py'
    T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
    lengths={}
    for name,compiler,dev in (('old-r3-v275',OLD,456),('new-v275',CC,0)):
        r=report(name,tool,compiler)
        require(r['rows']==rows and r['cases']==720 and r['deviations']==dev and not r['rejected'],'length grid')
        seen=bad=0;distribution={}
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
            got=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
            require(got==[[x[k] for k in ('index','code','alternative','length')] for x in q['results']],'length replay')
            for x in q['results']:
                f=d/('seq-%03d.s'%x['index']);require(sha(f)==x['sequence_sha256'],'sequence')
                nwords=len(T['instructions'](f.read_text()))
                row=rows[x['index']];kind=row['shape'];code=row['code']
                if kind in ('reg','slot','stack','indirect'):
                    want=80 if code==78 else 75 if code==80 else 19 if kind=='reg' else 21
                elif kind=='constant' and row['size']==1:
                    want={78:71,79:14,80:67}[code]
                else:
                    want=1 if code==80 or (code==78 and kind=='constant') else 2
                require(nwords==x['emitted']==want and x['code']==code and x['alternative']==0,'emitted length')
                if name=='new-v275':require(sha(w/'old-r3-v275'/q['profile']/f.name)==sha(f),'printer delta')
                bad+=x['length']!=nwords;seen+=1
                k='%d:%s:%d:%d'%(code,kind,row['size'],nwords)
                distribution[k]=distribution.get(k,0)+1
        require(seen==720 and bad==dev,'length counts')
        lengths[name]=dict(cases=seen,deviations=bad,distribution=distribution)
    print('PASS 456 old length deviations, 720 current exact lengths',flush=True)
    tool='test-gcc-pdp6-signed-storehi-exec-v275.py'
    E=runpy.run_path(str(ROOT/'tools'/tool));r=report('exec-v275',tool,CC)
    require(r['printer_sha256']==reports['new-v275.json'] and r['planned_cells']==r['completed_cells']==28,'execution extent')
    pp=load(w/'new-v275.json');pos=neg=0
    for g in r['rows']:
        d=w/'exec-v275'/g['cell']
        f=w/'new-v275'/g['profile']/('seq-%03d.s'%g['row'])
        require(sha(f)==g['sequence_sha256'],'sequence')
        vv=list(E['vectors'](rows[g['row']]))
        if g['negative']:vv=vv[:1]
        require(E['harness'](f.read_text(),vv,g['negative'])==(d/'oracle.s').read_text(),'execution oracle')
        require(g['checks']==len(vv) and sha(d/'oracle.s')==g['source_sha256'],'execution source')
        objs=[d/'0.dobj',d/'1.dobj'];require([sha(f) for f in objs]==g['objects'],'objects')
        addr,link=C['replay'](objs,{},d,(),False)
        require(all(g[k]==v for k,v in link.items()),'link')
        logs=guest(None,d,addr,None,(1,1) if g['negative'] else (0,0),True)
        require(all(g[k]==v for k,v in logs.items()),'model logs')
        if g['negative']:neg+=2
        else:pos+=2*len(vv)
    require(pos==608==r['positive_checks'] and neg==12==r['negative_runs'],'execution counts')
    print('PASS 56 new model outcomes, 608 positive checks',flush=True)
    natural={}
    for name in NATURAL:
        r=report(name+'-v275','test-gcc-pdp6-signed-storehi-natural-v275.py',CC)
        require(r['completed_cells']==16 and not r['wrong_result_cells'] and len(r['rows'])==16,'natural')
        for x in r['rows']:
            d=w/(name+'-v275')/x['cell'];require(x['reused'] and x['expected']==[0,0],'retained natural')
            files(d,x,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
            require(x['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
            prev=Path(x['reuse_source'])
            for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                require(sha(prev/f)==sha(d/f),'reused natural '+f)
        natural[name]=16
    print('PASS 48 natural cells, 96 retained outcomes',flush=True)
    prevbuild=base/'build-v274/gcc'
    norm=lambda s:re.sub(r'pdp10\.md:[0-9]+','pdp10.md:N',s)
    ga={f.name:sha(f) for f in prevbuild.glob('insn-*.c')}
    gb={f.name:sha(f) for f in build.glob('insn-*.c')}
    require(set(ga)==set(gb),'generated file extent')
    changed=[k for k in sorted(ga) if ga[k]!=gb[k]]
    require(set(changed)<=set(('insn-attrtab.c','insn-extract.c','insn-output.c')),'generated files')
    for n in ('insn-extract.c','insn-output.c'):
        require(norm((prevbuild/n).read_text())==norm((build/n).read_text()),'generated body identity')
    require(sha(prevbuild/'insn-codes.h')==sha(build/'insn-codes.h'),'code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v275'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](prevbuild/'cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625,'compiled table extent')
    for u,v in zip(x,y):
        require({**u,'name':norm(u['name'])}=={**v,'name':norm(v['name'])},'compiled row '+str(u['code']))
    inventory=M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json'
    require(sha(inventory)==old['original_dynamic_inventory_sha256'],'inventory')
    root=load(inventory)
    workqueue=[r for r in root['dynamic_roots'] if r['status']=='context-review-required']
    selected=[r for r in workqueue if r['code'] in (78,79,80)]
    require([r['id'] for r in selected]==['define_insn:*sloadhi_1','define_insn:*sloadhi_2','define_insn:storehi'],'root ids')
    reviews=old['bounded_dynamic_reviews']+[dict(original_code=r['code'],original_id=r['id'],current_code=r['code'],
                    original_body_sha256=r['generated_body_sha256'],status='reviewed-bounded-v275',
                    supported_scope='local signed native 18-bit loads, native and logical stores, strict lengths',
                    residual=['signed logical and exact-width precision semantics outside natural fixtures',
                              'ordered memory request and timing evidence, other address classes',
                              'full producer rebind'],global_qualification_complete=False) for r in selected]
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['retained_md_sha256'],'retained target profiles')
    result=dict(schema='gcc-pdp6-signed-storehi-bounded-v275',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,generated=gb,compiled_table_rows=625,generated_changes=changed,
                retained_profile_states=64,retained_md_sha256=sha(mdfile),
                report_sha256=reports,scripts_sha256=scripts,length_reports=lengths,
                strict_length_cases=720,old_length_deviations=456,positive_checks=608,
                negative_runs=12,natural=natural,fresh_guest_runs=56,retained_guest_runs=96,
                original_dynamic_inventory_sha256=sha(inventory),original_dynamic_context_queue=121,
                bounded_dynamic_reviews=reviews,original_dynamic_context_not_yet_reviewed=116,
                original_dynamic_full_qualification_pending=True,semantic_groups_unreviewed=197,
                original_lowering_roots_pending=104,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS bounded v275: 3 new original context reviews, 116 not yet reviewed')
if __name__=='__main__':main()
