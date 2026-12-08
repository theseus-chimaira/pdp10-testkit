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
ANCHOR='174d86f452edf6c13053aa888fff1e8ee942d54be828621d9cc94209a7e79794'
PARENT=M/'PDP6-GCC-EXPMED-NESTED-BOUNDED-20261207-V270.json'
OLD='e701ce821acfd6d3715a5cbb3e11e9507a9e8d5a2e0e69b3f9e630ff7aacd0a7'
CC='181e7e382bfd9d757a4b1090350d2801b3f8526a1830b2aba1a5784fffa3e4f2'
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
    prefix=w/'prefix-v271';cc=prefix/S['LIB'];lib=cc.parent;build=w/'build-v271/gcc'
    require(sha(cc)==sha(build/'cc1')==CC and sha(Path(old['candidate_prefix'])/S['LIB'])==OLD,'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    key='pdp10-gcc/gcc/expmed.c';before=w/'before-v271-expmed.c'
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
    diagnostics={}
    tool='test-gcc-pdp6-expmed-memory-v271.py'
    T=runpy.run_path(str(ROOT/'tools'/tool))
    for family in ('direct','nested'):
        for op in OPS:
            rows=[r for r in T['cases']() if r['op']==op and (r['nested']>=0)==(family=='nested')]
            src,checks=T['source'](rows)
            require(len(rows)==12 and checks==72,'oracle extent')
            for ver,compiler in (('old',OLD),('new',CC)):
                name=family+'-'+op+'-'+ver+'-v271';r=report(name,tool,compiler)
                require(r['rows']==rows and r['domain']==op and r['family']==family and r['planned_cells']==8,'domain')
                expected_ice=(8 if op!='write' else 4) if family=='nested' and ver=='old' else 0
                require(len(r['errors'])==expected_ice and r['completed_cells']==8-expected_ice,'cell extent')
                cases={(arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O2')}
                seen=set()
                for arch,bits,opt in sorted(cases):
                    cell='%s-%d-%s'%(arch,bits,opt);d=w/name/cell
                    require(src==(d/'oracle.c').read_text() and T['script'](rows,arch,bits,opt)==(d/'probe.gdb').read_text(),'source')
                    if expected_ice and (op!='write' or opt=='O0'):
                        log=(d/'gdb.log').read_text()
                        require('Internal compiler error in extract_insn' in log and 'DONE 1' in log,'ICE evidence '+cell)
                        require(any(e['cell']==str((arch,bits,opt)) for e in r['errors']),'ICE row')
                        diagnostics[name+'/'+cell]=dict(log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),source_sha256=sha(d/'oracle.c'))
                        continue
                    q=next(x for x in r['results'] if x['cell']==cell);seen.add(cell)
                    bad=family=='nested' and ver=='old'
                    require(q['status']==('guest-fail' if bad else 'pass') and q['checks']==checks and len(q['injections'])==12,'result '+cell)
                    files(d,q,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('probe.gdb','script_sha256'),('gdb.log','log_sha256')])
                    objs=[d/'crt.dobj',d/'oracle.dobj'];require([sha(f) for f in objs]==q['objects'],'objects')
                    replay(d,q,objs,arcs(bits,arch),(1,1) if bad else (0,0))
                require(seen=={q['cell'] for q in r['results']},'guest extent')
                domains[name]=dict(cells=8,ice=expected_ice,completed_cells=len(seen),
                    injections=12*len(seen),positive_checks=2*len(seen)*checks if not (family=='nested' and ver=='old') else 0)
    require(len(diagnostics)==20,'old ICE extent')
    print('PASS 20 old ICEs, 4 old wrong results, 24 old controls, 48 current cells',flush=True)
    reused=0
    for name in NATURAL:
        r=report(name+'-v271','test-gcc-pdp6-expmed-memory-natural-v271.py',CC)
        require(r['completed_cells']==16 and not r['errors'] and not r['wrong_result_cells'],'natural grid')
        for q in r['rows']:
            d=w/(name+'-v271')/q['cell']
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
    require(sha(mdfile)==old['retained_md_sha256'],'retained inventory')
    md=load(mdfile)
    require(md['cc1_sha256']=='742644a2546d6201617d669cac090527f8b88f42a0a32e5cb88e08387cd9ba59' and len(md['actual_cc1_states'])==64,'retained profiles')
    require(sha(build/'insn-output.c')==md['generated_output_sha256'] and
            sha(build/'insn-codes.h')==md['generated_codes_sha256'],'generated MD')
    generated={f.name:sha(f) for f in sorted(build.glob('insn-*.c'))}
    require(generated==old['generated'],'generated code identity')
    oldobjs={f.name:sha(f) for f in (base/'build-v270/gcc').glob('*.o')}
    newobjs={f.name:sha(f) for f in build.glob('*.o')}
    require(set(oldobjs)==set(newobjs) and len(oldobjs)==170,'build object extent')
    changed_objects=[k for k in sorted(oldobjs) if oldobjs[k]!=newobjs[k]]
    require(changed_objects==['expmed.o'],'build dependencies')
    # No target configuration or MD change: compare actual compiled table.
    # The retained profile states are not newly executed here.
    decoder=ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'
    s=decoder.read_text().replace('size==563*40 and opsize%24==0','size%40==0 and opsize%24==0').replace('range(563):','range(size//40):')
    ns={'__file__':str(decoder),'__name__':'decode_v271'};exec(compile(s,str(decoder),'exec'),ns)
    x,_=ns['decode'](base/'build-v270/gcc/cc1');y,_=ns['decode'](cc)
    require(len(x)==len(y)==625 and x==y,'compiled table')
    current=[r for n,r in domains.items() if '-new-' in n]
    require(sum(r['injections'] for r in current)==576 and
            sum(r['positive_checks'] for r in current)==6912,'new counts')
    fresh=96
    retained=224
    result=dict(schema='gcc-pdp6-expmed-memory-bounded-v271',parent_sha256=ANCHOR,
                cc1_sha256=CC,old_cc1_sha256=OLD,qualified_compiler_sha256=old['qualified_compiler_sha256'],
                private_work=str(w),candidate_prefix=str(prefix),script_sha256=sha(__file__),
                source_delta={key:dict(old=sha(before),new=sha(ROOT.parent/key))},
                compiled_table_rows=625,retained_profile_states=64,build_objects=170,changed_build_objects=changed_objects,retained_md_sha256=sha(mdfile),generated=generated,
                report_sha256=reports,scripts_sha256=scripts,domains=domains,
                old_wrong_result_cells=4,old_ice_cells=20,old_ice_artifacts=diagnostics,
                injection_cells=48,injections=576,positive_checks=6912,natural_cells=112,
                fresh_guest_runs=fresh,retained_guest_runs=retained,
                natural_reachability_of_failed_rtl_proven=False,
                other_subreg_consumers_pending=True,qualification_complete=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS bounded v271; 625 unchanged rows;',fresh,'fresh;',retained,'retained')
if __name__=='__main__':main()
