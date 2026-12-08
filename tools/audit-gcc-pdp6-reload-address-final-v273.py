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
ANCHOR='ed7cd7493fc85256be84ca4219750da3cc5205b701ff52dd11ff3b5cbc404c3b'
PARENT=M/'PDP6-GCC-PARADOXICAL-BOUNDED-20261207-V272.json'
OLD='335d5f99d485aae3ed60434d69b4d43ccc140bd074d058cf41a47ab2a0dc219c'
CC='c4ceb60739b7cb309d9d3d13362259c7927cacd1916be34300f594373e76c93b'
NATURAL=('gcc-pdp6-subreg-fields-v264','gcc-pdp6-narrow-pointer-v260',
         'gcc-pdp6-packed-wide-field-v203')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'parent')
    old=load(PARENT);base=Path(old['private_work']);p=load(S['T']['PARENT'])
    prefix=w/'prefix-v273';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v273/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/reload.c';before=w/'before-v273-reload.c'
    require(sha(before)!=sha(ROOT.parent/key),'source delta')
    srcdelta={key:dict(old=sha(before),new=sha(ROOT.parent/key))}
    for k,h in old['source_delta'].items():
        require(sha(ROOT.parent/k)==h['new'],'unchanged parent source')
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
    for kind in ('word','narrow'):
        tool='test-gcc-pdp6-reload-'+kind+'-address-v273.py'
        T=runpy.run_path(str(ROOT/'tools'/tool));rows=T['cases']()
        n=8 if kind=='word' else 36
        for ver,compiler in (('old',OLD),('new',CC)):
            name=('' if kind=='word' else 'narrow-')+ver+'-v273'
            r=report(name,tool,compiler)
            require(r['rows']==rows and r['cases']==4*n and len(r['profiles'])==4 and not r['errors'],'shape grid')
            deviations=0
            for q in r['profiles']:
                d=w/name/q['profile'];arch,bits=q['profile'].split('-')
                files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256'),('seed.s','seed_sha256')])
                require((d/'probe.gdb').read_text()==T['script'](rows,arch,int(bits)) and sha(d/'seed.s')==sha(d/'plain.s'),'shape script')
                observed=[]
                for l in (d/'gdb.log').read_text().splitlines():
                    if l.startswith('SHAPE '):
                        _,i,raw=l.split(' ',2);i=int(i);got=json.loads(raw);c=rows[i];want=T['expected'](c)
                        if ver=='old':
                            require(got==['mem',c['mid']+'mode',c['volatile'],['int',c['base']+c['off']]],'old raw byte address')
                        observed.append(dict(index=i,actual=got,expected=want,pass_shape=got==want))
                require(observed==q['results'] and len(observed)==len(rows),'shape replay')
                deviations+=sum(not x['pass_shape'] for x in observed)
            require(deviations==r['deviations']==((16 if kind=='word' else 144) if ver=='old' else 0),'deviation count')
            domains[name]=dict(shapes=4*n,deviations=deviations)
    print('PASS 176 current shapes; 160 baseline shape deviations',flush=True)
    tool='test-gcc-pdp6-reload-address-exec-v273.py'
    T=runpy.run_path(str(ROOT/'tools'/tool))
    for ver,compiler in (('old',OLD),('new',CC)):
        name='exec-'+ver+'-v273';r=report(name,tool,compiler)
        rows=[c for c in T['cases']() if ver=='new' or c['mode']=='SI']
        require(r['rows']==rows and not r['errors'] and r['planned_guests']==r['completed_guests']==10,'strict domain')
        for q in r['profiles']:
            d=w/name/q['profile'];arch,bits=q['profile'].split('-')
            files(d,q,[('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            require((d/'probe.gdb').read_text()==T['script'](arch,int(bits),rows) and sha(d/'seed.s')==sha(d/'plain.s'),'printer script')
            require(q['accepted']==len(rows) and not q['rejects'],'recognizer')
            for i,h in q['sequences'].items():
                require(sha(d/('seq-%03d.s'%int(i)))==h,'sequence')
        require(len(r['profiles'])==4,'profile extent')
        bad=pos=neg=0
        covered={}
        for g in r['guests']:
            d=w/name/g['cell'];pr=g['profile'];group=[(rows[i],(w/name/pr/('seq-%03d.s'%i)).read_text()) for i in g['rows']]
            text,n=T['harness'](group,g['negative']);require(text==(d/'oracle.s').read_text() and g['checks']==n,'guest oracle')
            files(d,g,[('oracle.s','source_sha256')]);objs=[d/'0.dobj',d/'1.dobj']
            require([sha(f) for f in objs]==g['objects'],'objects')
            failed=ver=='old' and not g['negative'] and group[0][0]['off']==4
            require(g['status']==('guest-fail' if failed else 'pass'),'result classification')
            replay(d,g,objs,{},(1,1) if g['negative'] or failed else (0,0))
            if failed:bad+=1
            if g['negative']:neg+=2
            else:
                covered.setdefault(pr,[]).extend(g['rows'])
                if not failed:pos+=2*n
        require(set(covered)=={'pdp6-71','pdp6-72'} and all(sorted(c)==list(range(len(rows))) for c in covered.values()),'guest coverage')
        require(bad==(4 if ver=='old' else 0) and neg==4 and pos==(56 if ver=='old' else 1120),'guest counts')
        domains[name]=dict(strict_cases=4*len(rows),wrong_cells=bad,positive_checks=pos,negative_runs=neg,guest_runs=20)
    print('PASS 4 baseline wrong cells and 160 current strict cases',flush=True)
    reused=0
    for name in NATURAL:
        r=report(name+'-v273','test-gcc-pdp6-reload-address-natural-v273.py',CC)
        require(r['completed_cells']==16 and not r['errors'] and not r['wrong_result_cells'],'natural grid')
        for q in r['rows']:
            d=w/(name+'-v273')/q['cell']
            files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')])
            require(q['input_sha256']==r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/(name+'.c')),'fixture')
            replay(d,q,[d/'crt.dobj',d/'oracle.dobj'],arcs(q['bits'],q['arch']),(0,0))
            if q['reused']:
                prev=Path(q['reuse_source'])
                for f in ('oracle.c','oracle.s','oracle.dobj','crt.dobj','guest.dxr','guest.map','aap.log','simh.log'):
                    require(sha(prev/f)==sha(d/f),'reused natural '+f)
                reused+=1
    require(reused==48,'natural reuse count')
    print('PASS 48 natural cells, all retained',flush=True)
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['retained_md_sha256'],'retained inventory')
    md=load(mdfile)
    require(md['cc1_sha256']=='742644a2546d6201617d669cac090527f8b88f42a0a32e5cb88e08387cd9ba59' and len(md['actual_cc1_states'])==64,'retained profiles')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and
            sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))}
    require(generated==old['generated'],'generated code identity')
    oldobjs={f.name:sha(f) for f in (base/'build-v272/gcc').glob('*.o')}
    newobjs={f.name:sha(f) for f in build.glob('*.o')}
    require(set(oldobjs)==set(newobjs) and len(oldobjs)==170,'build object extent')
    changed_objects=[k for k in sorted(oldobjs) if oldobjs[k]!=newobjs[k]]
    require(changed_objects==['reload.o'],'build dependencies')
    # No target configuration or MD change: compare actual compiled table.
    # The retained profile states are not newly executed here.
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v273'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-v272/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625 and x==y,'compiled table')
    fresh=20
    retained=96
    result=dict(schema='gcc-pdp6-reload-address-bounded-v273',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta=srcdelta,
                compiled_table_rows=625,retained_profile_states=64,build_objects=170,changed_build_objects=changed_objects,retained_md_sha256=sha(mdfile),generated=generated,
                report_sha256=reports,scripts_sha256=scripts,domains=domains,
                old_wrong_result_cells=4,old_shape_deviations=160,current_shape_cases=176,
                strict_cases=160,positive_checks=1120,negative_runs=4,natural_cells=48,
                fresh_guest_runs=fresh,retained_guest_runs=retained,
                natural_reachability_of_failed_rtl_proven=False,
                other_subreg_consumers_pending=True,qualification_complete=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v273; 625 unchanged rows;',fresh,'fresh;',retained,'retained')
if __name__=='__main__':main()
