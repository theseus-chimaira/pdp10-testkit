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
ANCHOR='9d2c46d87b2a295d52f0fd19b9864322699d00a1e91fe95119b0e58c6b26403a'
PARENT=M/'PDP6-GCC-FIELD-ADDRESS-BOUNDED-20261207-V268.json'
OLD='347122f583de8ac55c4765caac3c3c469dafc4387b2b489fe06a8cb0fa596ae8'
CC='742644a2546d6201617d669cac090527f8b88f42a0a32e5cb88e08387cd9ba59'
OPS=('read','sign','write')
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
    prefix=w/'prefix-v269';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v269/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/expmed.c';before=w/'before-v269-expmed.c'
    require(sha(before)!=sha(ROOT.parent/key),'source delta')
    for k,h in old['source_delta'].items():
        if k!=key:require(sha(ROOT.parent/k)==h['new'],'unchanged source '+k)
    reports={};scripts={}
    def report(name,tool,compiler):
        f=ROOT/'tools'/tool;r=load(w/(name+'.json'))
        require(r['cc1_sha256']==compiler,'report compiler '+name)
        if name!='md-v269':require(r['script_sha256']==sha(f),'script '+name)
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
    domains={}
    for op in OPS:
        for version,compiler in (('old',OLD),('new',CC),('distinct',CC)):
            tool=('test-gcc-pdp6-expmed-distinct-di-v269.py' if version=='distinct'
                  else 'test-gcc-pdp6-expmed-subreg-v269.py')
            T=runpy.run_path(str(ROOT/'tools'/tool));rows=[r for r in T['cases']() if r['op']==op]
            src,checks=T['source'](rows)
            name=('di-'+op if version=='distinct' else op+'-'+version)+'-v269'
            r=report(name,tool,compiler)
            require(r['rows']==rows and r['domain']==op and r['planned_cells']==r['completed_cells']==16 and not r['errors'],'expansion grid')
            require(len(rows)==(24 if version=='distinct' else 36) and checks==7*len(rows),'oracle extent')
            expected_id=15 if op=='write' else 3
            for q in r['results']:
                name0=q['cell'];arch,bits,opt=name0.split('-');d=w/name/name0
                require(q['status']==('guest-fail' if version=='old' else 'pass') and q['checks']==checks and len(q['injections'])==len(rows),'expansion status')
                require(src==(d/'oracle.c').read_text() and T['script'](rows,arch,int(bits),opt)==(d/'probe.gdb').read_text(),'source')
                files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
                objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'objects')
                replay(d,q,objs,arcs(bits,arch),(1,expected_id) if version=='old' else (0,0))
            domains[name]=dict(cells=16,injections=16*len(rows),checks=32*checks,
                               positive_checks=0 if version=='old' else 32*checks)
    print('PASS 48 old wrong-result cells, 96 current injection cells',flush=True)
    reused=0
    for name in NATURAL:
        r=report(name+'-v269','test-gcc-pdp6-expmed-natural-v269.py',CC)
        require(r['completed_cells']==16 and not r['errors'] and not r['wrong_result_cells'],'natural grid')
        for q in r['rows']:
            d=w/(name+'-v269')/q['cell']
            files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
            require(q['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
            replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),(0,0))
            if q['reused']:
                prev=Path(q['reuse_source'])
                for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                    require(sha(prev/f)==sha(d/f),'reused natural '+f)
                reused+=1
    require(reused==112,'natural reuse count')
    print('PASS 112 natural cells, all retained',flush=True)
    md=report('md-v269','inventory-gcc-pdp6-md-v122.py',CC);oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V268.json')
    require(md['actual_cc1_states']==oldmd['actual_cc1_states'] and len(md['actual_cc1_states'])==64,'profiles')
    require(md['definitions']==oldmd['definitions'],'MD definitions')
    generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))}
    require(generated==old['generated'],'generated code identity')
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v269'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-v268/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625 and x==y,'compiled table')
    result=dict(schema='gcc-pdp6-expmed-subreg-bounded-v269',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta={key:dict(old=sha(before),new=sha(ROOT.parent/key))},
                compiled_table_rows=625,profile_states=64,generated=generated,
                report_sha256=reports,scripts_sha256=scripts,domains=domains,
                old_wrong_result_cells=48,injection_cells=96,injections=2880,
                positive_checks=40320,natural_cells=112,
                fresh_guest_runs=192,retained_guest_runs=224,
                natural_reachability_of_failed_rtl_proven=False,
                other_subreg_consumers_pending=True,qualification_complete=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v269; 625 unchanged rows; 192 fresh and 224 retained outcomes')
if __name__=='__main__':main()
