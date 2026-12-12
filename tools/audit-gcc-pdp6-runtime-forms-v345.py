#!/usr/bin/env python3
"""Classify exact current runtime words with a live-source DAS observer.

The uninstrumented build must match the installed DAS. The instrumented
build must reproduce every archive member, including literal/data words.
Separate installed members from the eight uninstalled heap/stdio candidates.
An observed normalized form is not a measured cost or semantic proof.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
H=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-das-host-v218.py'))
O,T,sha,require=F['O'],F['T'],F['sha'],F['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json':'44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548',
 'PDP6-GCC-PHASE-G-BUILD-20261208-V332.json':'b5a22ca2654e30b120f2d209672e84f1a4de78f4c1a309bd7bf1347e7723ce9d',
 'PDP6-GCC-PHASE-G-HOST-HALFWORD-20261208-V339.json':'92e0b10708bd682d667b3f0acebac0ff9e95c610d86d1f259d34cb8bacf2e152',
 'PDP6-GCC-IMAGE-FORMS-20261207-V261.json':'2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--audit',action='store_true',help='Revalidate existing trace artifacts without rerunning the assembler')
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();
    if not a.audit:w.mkdir()
    else:require(w.is_dir(),'existing artifact directory')
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';dasroot=ROOT.parent/'das';source=dasroot/'das.c'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,build,host,prior=[load(M/n,h) for n,h in ANCHORS.items()];assert live['tool_sha256']==host['tool_sha256'];binding=host['source_rebuild_provenance']['das'];bw=Path(build['work'])
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
        require(sha(source)==binding['source_sha256'] and sha(dasroot/'das_native_runtime.h')==binding['header_sha256'],'DAS source drift')
    bind();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(k,None)
    def run(cmd,log):
        with log.open('wb') as f:subprocess.run(list(map(str,cmd)),env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
    trace_src=w/'das-trace-v345.c';instrumented=H['instrument'](source.read_text());trace=w/'das-trace-v345';plain=w/'das-plain-v345'
    if a.audit:
        require(trace_src.read_text()==instrumented and trace.is_file(),'existing observer source/binary')
    else:
        trace_src.write_text(instrumented,encoding='ascii')
        run(['cc','-O2','-DDAS_HOST','-o',plain,source],w/'plain-build.log');run(['cc','-O2','-DDAS_HOST','-I'+str(dasroot),'-o',trace,trace_src],w/'trace-build.log')
    require(sha(plain)==sha(bin/'das'),'plain host build identity')
    known={tuple(r['form']):r for r in prior['forms']};require(len(known)==len(prior['forms']),'historical form uniqueness')
    gcc=load(bw/'libgcc.json',build['reports']['libgcc.json']);optional=load(bw/'optional.json',build['reports']['optional.json']);arcs={k:O['archive'](lib/k) for k in list(gcc['archive_sha256'])+[r['archive'] for r in optional['rows']]};require(len(arcs)==20 and sum(len(r['members']) for r in arcs.values())==263,'archive domain')
    def traced(src,d,flags,expected=None):
        raw=d/'plain.dobj';obj=d/'trace.dobj'
        if not a.audit:
            d.mkdir();run([bin/'das',*flags,'-O',raw,src],d/'plain.log');run([trace,*flags,'-O',obj,src],d/'trace.log')
        require(sha(raw)==sha(obj),'instrumentation changed object '+str(src))
        if expected:require(sha(obj)==expected,'recorded build object '+str(src))
        o=O['object_data'](O['words'](obj));k,rewrites=T['trace'](d/'trace.log',o['text']+o['data']);require('I' not in k[len(o['text']):],'instruction in DATA');forms=F['form_counts'](o,k[:len(o['text'])],o['text'],False)
        return o,dict(source=str(src),source_sha256=sha(src),object_sha256=sha(obj),trace_sha256=sha(d/'trace.log'),artifact=str(d),text_words=len(o['text']),data_words=len(o['data']),bss_words=o['bss'],text_kinds=dict(Counter(k[:len(o['text'])])),data_kinds=dict(Counter(k[len(o['text']):])),rewrites=rewrites,forms=F['pairs'](forms),new_normalized_forms=F['pairs'](Counter({f:n for f,n in forms.items() if f not in known})))
    def gccjob(r):
        src=bw/'libgcc/members'/r['member']/'member.s';require(sha(src)==r['assembly_sha256'],'libgcc assembly identity');d=w/'libgcc'/r['member'];d.parent.mkdir(parents=True,exist_ok=True);o,q=traced(src,d,['-C'],r['object_sha256']);require(o==arcs[r['archive']]['members'][r['offset']],'archive body');return dict(archive=r['archive'],offset=r['offset'],member=r['member'],**q)
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(gccjob,gcc['rows']))
    require(len(rows)==220,'libgcc domain');print('PASS 220 installed libgcc member traces',flush=True)
    # The current optional build supplies common neutral members plus
    # raw-72 C variants. The eight intentionally retained older archives
    # have a separate exact assembly reconstruction from v332.
    pooldir=w/'optional';pooldir.mkdir(exist_ok=a.audit);ow=bw/'optional';sources=sorted((ow/'native').glob('*.s'))+sorted((ow/'raw').glob('*.s'))+sorted(ow.glob('old-*/*.a/member.s'))
    pool=[]
    for i,src in enumerate(sources):
        o,q=traced(src,pooldir/('%03d'%i),['-F','-C']);pool.append((o,q))
    candidates=[]
    for r in optional['rows']:
        name=r['archive'];archive=arcs[name];cand=Path(r['current_path']);require(sha(cand)==r['current_sha256'],'candidate archive identity');new=O['archive'](cand)
        def match(obj):
            hits=[q for o,q in pool if o==obj];require(hits,'no exact optional assembly '+name);require(len({json.dumps(x['forms'],sort_keys=True) for x in hits})==1,'ambiguous instruction form classification');require(len({json.dumps(x['text_kinds'],sort_keys=True) for x in hits})==1,'ambiguous text kind classification');return hits[0]
        def exports(arc,off):return sorted(k for k,v in arc['index'].items() if v==off)
        for off,obj in sorted(archive['members'].items()):
            q=match(obj);ex=exports(archive,off);rows.append(dict(archive=name,offset=off,exports=ex,**q))
            offsets={new['index'][k] for k in ex};require(len(offsets)==1,'candidate export group');no=offsets.pop();require(exports(new,no)==ex,'candidate exports');nobj=new['members'][no]
            if obj!=nobj:
                c=match(nobj);candidates.append(dict(archive=name,exports=ex,installed_offset=off,candidate_offset=no,installed=q,candidate=c,word_delta={k:c[k]-q[k] for k in ('text_words','data_words','bss_words')},instruction_delta=c['text_kinds'].get('I',0)-q['text_kinds'].get('I',0)))
    require(len(rows)==263 and len({(r['archive'],r['offset']) for r in rows})==263,'installed member coverage');require(len(candidates)==8,'retained candidate extent');print('PASS 43 optional installed members; eight different uninstalled candidates',flush=True)
    allforms=Counter();kinds=Counter()
    for r in rows:
        allforms.update({tuple(f):n for f,n in r['forms']});kinds.update(r['text_kinds'])
    missing=Counter({f:n for f,n in allforms.items() if f not in known});bind()
    out=dict(schema='gcc-pdp6-runtime-forms-v345',parent_sha256=ANCHORS,script_sha256=sha(Path(__file__)),artifact_audit=a.audit,source_sha256=sha(source),header_sha256=sha(dasroot/'das_native_runtime.h'),trace_source_sha256=sha(trace_src),trace_binary_sha256=sha(trace),plain_binary_sha256=sha(plain),installed_sha256=live['installed_sha256'],tool_sha256=live['tool_sha256'],rows=rows,candidates=candidates,counts=dict(archives=len(arcs),members=len(rows),candidate_members=len(candidates),text_kinds=dict(kinds),distinct_unlinked_forms=len(allforms),unlinked_forms_absent_from_historical_ledger=len(missing)),forms=F['pairs'](allforms),unmatched_normalized_forms=F['pairs'](missing),cost_rebind_complete=False,full_context_complete=False,full_g3_complete=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['counts'],flush=True)
    for r in candidates:print(r['archive'],r['word_delta'],r['instruction_delta'],flush=True)

if __name__=='__main__':main()
