#!/usr/bin/env python3
"""Bind the address repair slice, including failed baseline executions."""
import argparse
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=S['sha'],S['load'],S['require']
C,O,guest=S['C'],S['O'],S['guest']
ANCHOR='c0ad23e2b9604ddf174f1f2ab6fe7868fa96cb53478ae81bc2ce40e30fb3535b'
PARENT=M/'PDP6-GCC-MEM-SUBREG-BOUNDED-20261207-V267.json'
OLD='b33f4149d2bc367a1e4bfc7ae505a163db8c90c161c9d2cecf590c389a3920d2'
CC='347122f583de8ac55c4765caac3c3c469dafc4387b2b489fe06a8cb0fa596ae8'
OPS=('change','adjust','replace','offset','automodify')
NATURAL=('gcc-pdp6-subreg-fields-v264','gcc-pdp6-halfword-signed-pointer-v262',
         'gcc-pdp6-narrow-pointer-v260','gcc-native-narrow-index-v61a',
         'gcc-pdp6-packed-volatile-pair-v196','gcc-pdp6-packed-wide-field-v203',
         'gcc-pdp6-packed-word-stride-v191')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'parent')
    old=load(PARENT);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v268';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v268/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/emit-rtl.c';before=w/'before-v268-emit-rtl.c'
    require(sha(before)==old['source_delta'][key]['new'] and sha(before)!=sha(ROOT.parent/key),'source delta')
    for k,h in old['source_delta'].items():
        if k!=key:require(sha(ROOT.parent/k)==h['new'],'unchanged source '+k)
    reports={};scripts={}
    def report(name,tool,compiler):
        f=ROOT/'tools'/tool;r=load(w/(name+'.json'))
        require(r['cc1_sha256']==compiler,'report compiler '+name)
        if name!='md-v268':require(r['script_sha256']==sha(f),'script '+name)
        reports[name+'.json']=sha(w/(name+'.json'));scripts[tool]=sha(f)
        return r
    def files(d,r,pairs):
        for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))
    def replay(d,r,objs,archives,want):
        addr,link=C['replay'](objs,archives,d,(),False)
        require(all(r[k]==v for k,v in link.items()),'link '+str(d))
        logs=guest(None,d,addr,None,want,True)
        require(all(r[k]==v for k,v in logs.items()),'guest logs')
    def arcs(bits,arch):
        raw='raw72/' if int(bits)==72 else ''
        names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        return {n:O['archive'](lib/n) for n in names}
    tool='test-gcc-pdp6-field-address-shape-v268.py';T=runpy.run_path(str(ROOT/'tools'/tool))
    shape_counts={};ice={}
    for op in OPS:
        rows=[r for r in T['cases']() if r['op']==op]
        for version,compiler in (('old',OLD),('new',CC)):
            name=op+'-'+version+'-v268';r=report(name,tool,compiler)
            require(r['rows']==rows and r['operation']==op,'shape domain')
            if op=='offset' and version=='old':
                require(r['cases']==0 and len(r['errors'])==4 and not r['profiles'],'old offset ICE extent')
                for arch in ('base','pdp6'):
                    for bits in (71,72):
                        profile='%s-%d'%(arch,bits);d=w/name/profile
                        require((d/'probe.gdb').read_text()==T['script'](rows,arch,bits),'old script')
                        require('Internal compiler error in change_address_1' in (d/'gdb.log').read_text(),'old ICE')
                        ice[profile]=dict(log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
                continue
            require(r['cases']==48 and len(r['profiles'])==4 and not r['errors'] and not r['deviations'],'shape extent')
            for q in r['profiles']:
                d=w/name/q['profile'];arch,bits=q['profile'].split('-')
                files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
                require((d/'probe.gdb').read_text()==T['script'](rows,arch,int(bits)) and sha(d/'seed.s')==sha(d/'plain.s'),'shape script')
                observed=[]
                for l in (d/'gdb.log').read_text().splitlines():
                    if l.startswith('SHAPE '):
                        _,i,raw=l.split(' ',2);i=int(i);got=json.loads(raw);want=T['expected'](rows[i])
                        observed.append(dict(index=i,actual=got,expected=want,pass_shape=got==want))
                require(observed==q['results'] and len(observed)==len(rows) and all(x['pass_shape'] for x in observed),'shape replay')
            shape_counts[name]=r['cases']
    print('PASS 192 old controls, four old ICE profiles, 240 current shapes',flush=True)
    tool='test-gcc-pdp6-field-offset-expand-v268.py';T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']();src,checks=T['source'](rows)
    require(len(rows)==48 and checks==288,'injection oracle size')
    for version,compiler in (('old',OLD),('new',CC)):
        name='expand-'+version+'-v268';r=report(name,tool,compiler)
        require(r['rows']==rows and r['planned_cells']==r['completed_cells']==16 and not r['errors'],'expansion grid')
        for q in r['results']:
            name0=q['cell'];arch,bits,opt=name0.split('-');d=w/name/name0
            require(q['status']==('guest-fail' if version=='old' else 'pass') and q['checks']==checks and len(q['injections'])==48,'expansion status')
            require(src==(d/'oracle.c').read_text() and T['script'](rows,arch,int(bits),opt)==(d/'probe.gdb').read_text(),'source')
            files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'objects')
            replay(d,q,objs,arcs(bits,arch),(1,1) if version=='old' else (0,0))
    print('PASS 16 old wrong-result cells and 16 corrected cells',flush=True)
    reused=0
    for name in NATURAL:
        r=report(name+'-v268','test-gcc-pdp6-field-address-natural-v268.py',CC)
        require(r['completed_cells']==16 and not r['errors'] and not r['wrong_result_cells'],'natural grid')
        for q in r['rows']:
            d=w/(name+'-v268')/q['cell']
            files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
            require(q['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
            replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),(0,0))
            if q['reused']:
                prev=Path(q['reuse_source'])
                for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                    require(sha(prev/f)==sha(d/f),'reused natural '+f)
                reused+=1
    require(reused==96,'natural reuse count')
    print('PASS 112 natural cells, 96 retained',flush=True)
    md=report('md-v268','inventory-gcc-pdp6-md-v122.py',CC);oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V267.json')
    require(md['actual_cc1_states']==oldmd['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'profiles')
    require(md['definitions']==oldmd['definitions'],'MD definitions')
    generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))}
    require(generated==old['generated'],'generated code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v268'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-r3-v267/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625 and x==y,'compiled table')
    result=dict(schema='gcc-pdp6-field-address-bounded-v268',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta={key:dict(old=sha(before),new=sha(ROOT.parent/key))},
                compiled_table_rows=625,profile_states=64,generated=generated,
                report_sha256=reports,scripts_sha256=scripts,old_ice_profiles=ice,
                old_shape_controls=192,current_shape_cases=240,old_wrong_result_cells=16,
                injection_cells=16,injections=768,positive_checks=9216,natural_cells=112,
                fresh_guest_runs=64,retained_guest_runs=192,
                natural_reachability_of_failed_rtl_proven=False,
                other_subreg_consumers_pending=True,qualification_complete=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v268; 625 unchanged rows; 64 fresh and 192 retained outcomes')
if __name__=='__main__':main()
