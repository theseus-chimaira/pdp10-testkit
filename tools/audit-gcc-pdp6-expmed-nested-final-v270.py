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
ANCHOR='f83c2b369814e88a72ca5f40170ae7871436b9557c341a69d86e812e112ae206'
PARENT=M/'PDP6-GCC-EXPMED-SUBREG-BOUNDED-20261207-V269.json'
OLD='742644a2546d6201617d669cac090527f8b88f42a0a32e5cb88e08387cd9ba59'
CC='e701ce821acfd6d3715a5cbb3e11e9507a9e8d5a2e0e69b3f9e630ff7aacd0a7'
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
    prefix=w/'prefix-v270';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v270/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/expmed.c';before=w/'before-v270-expmed.c'
    require(sha(before)==old['source_delta'][key]['new'] and sha(before)!=sha(ROOT.parent/key),'source delta')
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
    jobs=[]
    for family in ('hi','nested'):
        for op in OPS:
            for ver,compiler in (('old',OLD),('new',CC)):
                jobs.append((family+'-'+op+'-'+ver+'-v270',
                             'test-gcc-pdp6-expmed-nested-v270.py',family,op,ver,compiler,
                             16,4 if family=='hi' else 40))
    for op in OPS:
        jobs.append(('distinct-'+op+'-v270','test-gcc-pdp6-expmed-nested-distinct-v270.py',
                     'nested',op,'distinct',CC,8,32))
        jobs.append(('direct-'+op+'-v270','test-gcc-pdp6-expmed-direct-rebind-v270.py',
                     None,op,'direct',CC,16,36))
    for name,tool,family,op,ver,compiler,cells,nrows in jobs:
        T=runpy.run_path(str(ROOT/'tools'/tool))
        rows=[r for r in T['cases']() if r['op']==op and
              (family is None or (r['inner']=='HI')==(family=='hi'))]
        src,checks=T['source'](rows)
        r=report(name,tool,compiler)
        require(r['rows']==rows and r['domain']==op and r['planned_cells']==r['completed_cells']==cells and not r['errors'],'expansion grid '+name)
        require(len(rows)==nrows and checks==7*len(rows),'oracle extent')
        if family:require(r['family']==family,'family')
        expected_id=15 if op=='write' else 3
        reused=0
        if ver=='direct':
            priorfile=base/(op+'-new-v269.json')
            require(sha(priorfile)==old['report_sha256'][priorfile.name],'direct parent')
            prior=load(priorfile)
            bycell={q['cell']:q for q in prior['results']}
        for q in r['results']:
            name0=q['cell'];arch,bits,opt=name0.split('-');d=w/name/name0
            require(q['status']==('guest-fail' if ver=='old' else 'pass') and q['checks']==checks and len(q['injections'])==len(rows),'expansion status '+name)
            require(src==(d/'oracle.c').read_text() and T['script'](rows,arch,int(bits),opt)==(d/'probe.gdb').read_text(),'source')
            files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
            objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'objects')
            replay(d,q,objs,arcs(bits,arch),(1,expected_id) if ver=='old' else (0,0))
            if q.get('reused'):
                require(ver=='direct','reuse scope')
                prev=bycell[name0]
                require(prev['status']=='pass' and all(q[k]==prev[k] for k in ('assembly_sha256','objects','image_sha256','map_sha256','aap_log_sha256','simh_log_sha256')),'direct reuse')
                reused+=1
        domains[name]=dict(cells=cells,injections=cells*len(rows),
                           positive_checks=0 if ver=='old' else 2*cells*checks,
                           reused_cells=reused,version=ver,
                           fresh_guest_runs=0 if ver=='old' else 2*(cells-reused))
    print('PASS 96 old wrong-result cells, 120 new cells, 48 direct rebind cells',flush=True)
    reused=0
    for name in NATURAL:
        r=report(name+'-v270','test-gcc-pdp6-expmed-nested-natural-v270.py',CC)
        require(r['completed_cells']==16 and not r['errors'] and not r['wrong_result_cells'],'natural grid')
        for q in r['rows']:
            d=w/(name+'-v270')/q['cell']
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
    mdfile=M/'PDP6-GCC-MD-INVENTORY-20261207-V269.json'
    require(sha(mdfile)==old['report_sha256']['md-v269.json'],'retained inventory')
    md=load(mdfile)
    require(md['cc1_sha256']==OLD and len(md['actual_cc1_states'])==64,'retained profiles')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and
            sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))}
    require(generated==old['generated'],'generated code identity')
    oldobjs={f.name:sha(f) for f in (base/'build-v269/gcc').glob('*.o')}
    newobjs={f.name:sha(f) for f in build.glob('*.o')}
    require(set(oldobjs)==set(newobjs) and len(oldobjs)==170,'build object extent')
    changed_objects=[k for k in sorted(oldobjs) if oldobjs[k]!=newobjs[k]]
    require(changed_objects==['expmed.o'],'build dependencies')
    # No target configuration or MD change: compare actual compiled table.
    # The retained profile states are not newly executed here.
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v270'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-v269/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625 and x==y,'compiled table')
    current=[r for r in domains.values() if r['version'] in ('new','distinct')]
    direct=[r for r in domains.values() if r['version']=='direct']
    require(sum(r['injections'] for r in current)==2880 and
            sum(r['positive_checks'] for r in current)==40320,'new counts')
    fresh=sum(r['fresh_guest_runs'] for r in current+direct)
    retained=224+2*sum(r['reused_cells'] for r in direct)
    result=dict(schema='gcc-pdp6-expmed-nested-bounded-v270',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta={key:dict(old=sha(before),new=sha(ROOT.parent/key))},
                compiled_table_rows=625,retained_profile_states=64,build_objects=170,changed_build_objects=changed_objects,retained_md_sha256=sha(mdfile),generated=generated,
                report_sha256=reports,scripts_sha256=scripts,domains=domains,
                old_wrong_result_cells=96,injection_cells=120,injections=2880,
                positive_checks=40320,natural_cells=112,
                direct_rebind_cells=48,direct_rebind_injections=1728,
                fresh_guest_runs=fresh,retained_guest_runs=retained,
                natural_reachability_of_failed_rtl_proven=False,
                other_subreg_consumers_pending=True,qualification_complete=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v270; 625 unchanged rows;',fresh,'fresh;',retained,'retained')
if __name__=='__main__':main()
