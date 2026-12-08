#!/usr/bin/env python3
"""Reconcile two original G2 emission roots with bounded current evidence.

No new simulator execution. The original source inventory is immutable;
this report is an overlay of the two reviewed roots, not a global rebind.
"""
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
ANCHOR='c4d0536b94875116691e6c3a9a2ad748b8810213faa02cbf8e8a239b0091fc10'
OLD='c4ceb60739b7cb309d9d3d13362259c7927cacd1916be34300f594373e76c93b'
CC='dfe7116b37860c394727d50fe5361406ae7dd358f953c8858519ddf8dc52daae'
NATURAL=('gcc-pdp6-halfword-signed-pointer-v262','gcc-pdp6-narrow-pointer-v260',
         'gcc-native-narrow-index-v61a')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    parent=M/'PDP6-GCC-RELOAD-ADDRESS-BOUNDED-20261207-V273.json'
    require(sha(parent)==ANCHOR,'v273')
    old=load(parent);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v274';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v274/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    src={}
    for n,h in (('pdp10.c','3423b56db975bf3eacc5d6dcfac207e06d4fe24ac587881d610b3f3294a1912a'),
                ('pdp10.md','2c224c1ced69a58c0f91a6683ad9cc5cf3219fdeb3e3e3bc172fc01427ea1806'),
                ('pdp10-protos.h','3e1d78a81828d7116400500b466504a87b0e6c7c4eff8848fc692e60d2519dc4')):
        k='pdp10-gcc/gcc/config/pdp10/'+n;b=w/('before-v274-'+n);f=ROOT.parent/k
        require(sha(b)==h and sha(f)!=h,'source ancestry '+n)
        src[k]=dict(old=h,new=sha(f))
    for k,h in old['source_delta'].items():require(sha(ROOT.parent/k)==h['new'],'unchanged parent source')
    md='pdp10-gcc/gcc/config/pdp10/pdp10.md'
    after=(ROOT.parent/md).read_text()
    attr='''"
  [(set (attr "length")
        (symbol_ref "pdp10_loadhi_length (operands[1])"))])'''
    require(after.count(attr)==2 and after.replace(attr,'")')==(w/'before-v274-pdp10.md').read_text(),'exact MD delta')
    c=(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c').read_text()
    b=(w/'before-v274-pdp10.c').read_text()
    start=c.index('/* Count inline instruction words for an unsigned halfword load.')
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
    length_reports={}
    for name,tool,compiler,n,dev in (
            ('old-v274','test-gcc-pdp6-loadhi-length-v274.py',OLD,576,336),
            ('new-v274','test-gcc-pdp6-loadhi-length-v274.py',CC,576,0),
            ('native-address-v274','test-gcc-pdp6-loadhi-native-address-length-v274.py',CC,96,0)):
        r=report(name,tool,compiler);T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
        require(r['rows']==rows and r['cases']==n and r['deviations']==dev and not r['rejected'],'length grid')
        seen=bad=0
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer identity')
            got=[list(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
            require(got==[[x[k] for k in ('index','code','alternative','length')] for x in q['results']],'length replay')
            for x in q['results']:
                f=d/('seq-%03d.s'%x['index']);require(sha(f)==x['sequence_sha256'],'sequence')
                text=f.read_text();nwords=len(T['instructions'](text))
                row=rows[x['index']];kind=row['shape']
                want=18 if kind=='reg' else 20 if kind in ('slot','stack','indirect') else 13 if kind=='constant' and row['size']==1 else 1
                require(nwords==x['emitted']==want and x['code']==row['code'] and x['alternative']==0,'emitted length')
                if name=='new-v274':require(sha(w/'old-v274'/q['profile']/f.name)==sha(f),'printer delta')
                bad+=x['length']!=nwords;seen+=1
        require(seen==n and bad==dev,'length counts')
        length_reports[name]=dict(cases=n,deviations=dev)
    print('PASS 336 old length deviations, 672 current exact lengths',flush=True)
    q=report('reprint-v274','audit-gcc-pdp6-loadhi-reprint-v274.py',CC)
    f263=M/'PDP6-GCC-LOADHI-BOUNDED-REVIEW-20261207-V263.json'
    f264=M/'PDP6-GCC-LOADHI-SUBREG-REVIEW-20261207-V264.json'
    require(sha(f263)==q['parent_v263_sha256']=='8de5314f9be060ad7d1711dd98cc21ae1b040237b897ad15eb313e13df93759a','v263')
    require(sha(f264)==q['parent_v264_sha256']=='51975eadc95774b120f5b8a8870303f2e272390b330223bdfd4d7168944b08d5','v264')
    p263,p264=load(f263),load(f264);prior=Path(p263['private_work'])
    require(len(q['rows'])==16 and q['strict_cases']==2032,'reprint extent')
    for row in q['rows']:
        tag=row['family'];name=row['profile'];d=w/'reprint-v274'/(tag+'-'+name)
        f=prior/(tag+'.json');p0=p264 if tag=='constant-v264' else p263
        require(sha(f)==q['families'][tag]['report_sha256']==p0['report_sha256'][f.name],'retained report')
        r=next(x for x in load(f)['profiles'] if x['profile']==name)
        require(row['sequences']==r['sequences'],'reprint identities')
        files(d,row,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
        for i,h in row['sequences'].items():
            f='seq-%03d.s'%int(i);require(sha(d/f)==sha(prior/tag/name/f)==h,'reprint bytes')
    # Previous finalized reports already reconstructed the images and
    # decoded ordered memory requests. Check retained bytes; do not
    # repeat the link/observer/simulator computation of that evidence.
    old_cells=neg=0
    evidence={}
    for tag,rep,p0 in (('context-r2-v263','context-audit-v263',p263),
                       ('stack-v263','stack-v263',p263),
                       ('stack-r2-v263','stack-r2-v263',p263),
                       ('constant-v264','constant-v264',p264)):
        f=prior/(rep+'.json');require(sha(f)==p0['report_sha256'][f.name],'retained execution report')
        r=load(f);count=0
        for g in r['guests']:
            if tag=='stack-v263' and r['rows'][g['row']]['disp']==0:continue
            if 'request_ok' in g:require(g['request_ok'],'request proof')
            if 'status' in g:require(g['status']=='pass','retained result')
            d=prior/tag/g['cell']
            files(d,g,[('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256'),('watch.log','watch_sha256')])
            require([sha(d/('%d.dobj'%i)) for i in range(len(g['objects']))]==g['objects'],'objects')
            count+=1;neg+=2*bool(g['negative'])
        old_cells+=count;evidence[rep]=dict(sha256=sha(f),cells=count,guest_runs=2*count)
    require(old_cells==716 and neg==160 and q['retained_guest_runs']==1432,'retained guest extent')
    print('PASS 2032 printer identities, 1432 retained model outcomes',flush=True)
    natural={}
    for name in NATURAL:
        r=report(name+'-v274','test-gcc-pdp6-loadhi-length-natural-v274.py',CC)
        require(r['completed_cells']==16 and not r['wrong_result_cells'] and len(r['rows'])==16,'natural')
        for x in r['rows']:
            d=w/(name+'-v274')/x['cell'];require(x['reused'] and x['expected']==[0,0],'retained natural')
            files(d,x,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
            require(x['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
            prev=Path(x['reuse_source'])
            for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                require(sha(prev/f)==sha(d/f),'reused natural '+f)
        natural[name]=16
    # Bind the measured v262 cost images only where the image is exact.
    partial=prior/'partial-v262.json';require(sha(partial)=='22d42fec36e0d625a3bdf9328f643688c20895ac0843e2e7f522bd5ce7e680bb','v262 partial')
    pv=load(partial);cost=prior/'cost-v262.json'
    require(sha(cost)==pv['report_sha256'][cost.name],'cost report')
    costs=load(cost);costfixture=NATURAL[0]+'-r3-v262';f=prior/(costfixture+'.json')
    require(sha(f)==costs['new_report_sha256']==pv['report_sha256'][f.name],'cost inputs')
    rr=load(f);bycell={x['cell']:x for x in rr['rows']}
    current=load(w/(NATURAL[0]+'-v274.json'));cost_matches=[]
    for x in current['rows']:
        d=w/(NATURAL[0]+'-v274')/x['cell'];prev=bycell[x['cell']]
        if x['image_sha256']!=prev['image_sha256']:continue
        row=next(z for z in costs['rows'] if z['cell']==x['cell'])
        require(sha(prior/costfixture/x['cell']/'guest.dxr')==sha(d/'guest.dxr'),'cost image')
        log=prior/'cost-v262'/x['cell']/'new.log';require(sha(log)==row['new']['log_sha256'],'timing log')
        cost_matches.append(dict(cell=x['cell'],image_sha256=x['image_sha256'],measurement=row['new']))
    print('PASS 48 natural cells, retained timing images',len(cost_matches),flush=True)
    # Generated extraction and printer bodies are identical except MD
    # source line names. The attribute table changes only for 76/77.
    prevbuild=base/'build-v273/gcc'
    norm=lambda s:re.sub(r'pdp10\.md:[0-9]+','pdp10.md:N',s)
    ga={f.name:sha(f) for f in prevbuild.glob('insn-*.c')}
    gb={f.name:sha(f) for f in build.glob('insn-*.c')}
    require(set(ga)==set(gb),'generated file extent')
    changed=[k for k in sorted(ga) if ga[k]!=gb[k]]
    require(changed==['insn-attrtab.c','insn-extract.c','insn-output.c'],'generated files')
    for n in ('insn-extract.c','insn-output.c'):
        require(norm((prevbuild/n).read_text())==norm((build/n).read_text()),'generated body identity')
    extra='''    case 77:
    case 76:
      extract_constrain_insn_cached (insn);
      return pdp10_loadhi_length (operands[1]);

'''
    attr=(build/'insn-attrtab.c').read_text()
    require(attr.count(extra)==1 and attr.replace(extra,'')==(prevbuild/'insn-attrtab.c').read_text(),'attribute table delta')
    require(sha(prevbuild/'insn-codes.h')==sha(build/'insn-codes.h'),'code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v274'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](prevbuild/'cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625,'compiled table extent')
    for u,v in zip(x,y):
        require({**u,'name':norm(u['name'])}=={**v,'name':norm(v['name'])},'compiled row '+str(u['code']))
    # Original 121-context review queue, not the later expansion of
    # the MD inventory. Explicitly retain other unfinished reviews.
    inventory=M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json'
    root=load(inventory)
    workqueue=[r for r in root['dynamic_roots'] if r['status']=='context-review-required']
    require(len(workqueue)==121,'original queue')
    selected=[r for r in workqueue if r['code'] in (76,77)]
    require([r['id'] for r in selected]==['define_insn:*loadhi','define_insn:*zloadhi'],'root ids')
    reviews=[dict(original_code=r['code'],original_id=r['id'],current_code=r['code'],
                  original_body_sha256=r['generated_body_sha256'],status='reviewed-bounded-v274',
                  supported_scope='local unsigned HI loads; strict register, core/stack pointer slot and canonical symbolic constants; native PRE_INC and indirect slot length/printer only',
                  static_length_complete_in_tested_domain=True,
                  residual=['native I=1 target addressing and fast-memory alias access requests',
                            'ordered native PRE_INC and indirect-slot execution requests',
                            'per-context execution timing and full producer rebind'],
                  global_qualification_complete=False) for r in selected]
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['retained_md_sha256'],'retained target profiles')
    result=dict(schema='gcc-pdp6-loadhi-length-bounded-v274',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=src,generated=gb,compiled_table_rows=625,generated_changes=changed,
                retained_profile_states=64,retained_md_sha256=sha(mdfile),
                report_sha256=reports,scripts_sha256=scripts,length_reports=length_reports,
                strict_length_cases=672,old_length_deviations=336,reprinted_cases=2032,
                invalid_historical_stack_cases=32,retained_request_report=evidence,
                old_execution_guest_runs=1432,negative_guest_runs=160,natural=natural,
                retained_guest_runs=1528,fresh_guest_runs=0,retained_cost_images=cost_matches,
                original_dynamic_inventory_sha256=sha(inventory),original_dynamic_context_queue=121,
                bounded_dynamic_reviews=reviews,original_dynamic_context_not_yet_reviewed=119,
                original_dynamic_full_qualification_pending=True,semantic_groups_unreviewed=197,
                original_lowering_roots_pending=104,dependency_scoped_rebind_pending=True,
                qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS bounded v274: 2 original context reviews, 119 not yet reviewed; 1528 retained outcomes')
if __name__=='__main__':main()
