#!/usr/bin/env python3
"""Rebind the eight V353 optional archives now installed.
Reuse V345 exact member/DAS trace classification. Do not equate an
unlinked form join with an exact linked timing measurement.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
import subprocess
import os

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
H=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-das-host-v218.py'))
O,T,sha,require=F['O'],F['T'],F['sha'],F['require']


def load(n,h):
    p=M/n
    require(sha(p)==h,'manifest '+n)
    return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args();w=a.work
    if not a.audit:w.mkdir()
    prefix=a.prefix;lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=ROOT.parent/'das'
    v345=load('PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085')
    v353=load('PDP6-GCC-PHASE-G-POINTER-SIZE-20261208-V353.json','8f4f0f01a912c1a85eb70ee0d18b2cf42e345f209ca0c76c5625d1d4063cd35d')
    v347=load('PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json','68494d03e71e11af80cf9e895ba58e832853ad341394992a0c47cb634e68eb09')
    dep=load('PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json','e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4')
    for n,h in dep['installed_files'].items():require(sha(prefix/n)==h,'installed '+n)
    require(sha(das/'das.c')==v345['source_sha256'] and sha(das/'das_native_runtime.h')==v345['header_sha256'],'DAS source')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    env.pop('DAS_SCRATCH',None)
    def run(cmd,log):
        with log.open('wb') as f:subprocess.run(list(map(str,cmd)),env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
    # The historical observer path contains a different executable today.
    # Build a versioned observer from the same bound source and compare
    # every produced object against the uninstrumented installed DAS.
    trace=w/'das-trace-v582';src=w/'das-trace-v582.c';instrumented=H['instrument']((das/'das.c').read_text())
    if not a.audit:src.write_text(instrumented,encoding='ascii')
    require(src.read_text()==instrumented,'observer source')
    plain=w/'das-plain-v582'
    if not a.audit:run(['cc','-O2','-DDAS_HOST','-o',plain,das/'das.c'],w/'plain-build.log')
    require(sha(plain)==sha(prefix/'bin/das')==v345['plain_binary_sha256'],'DAS plain rebuild')
    if not a.audit:run(['cc','-O2','-DDAS_HOST','-I'+str(das),'-o',trace,src],w/'trace-build.log')
    known={tuple(f) for f,n in v345['forms']}
    ref=dep['reports']['index-v567'];require(sha(Path(ref['path']))==ref['sha256'],'V567')
    index=json.loads(Path(ref['path']).read_text())
    dyn={tuple(z['form']) for k in ('dynamic_sequence_evidence','dynamic_ap_sequence_evidence') for r in index[k].values() for z in r.get('instructions',[])}
    ledger=load('PDP6-GCC-PRICE-LEDGER-20261206-V217.json',index['price_policy_ledger_sha256'])
    ledger={tuple(r['form']) for r in ledger['forms']}
    linked={tuple(r['form']) for r in v347['form_joins']}
    # Reuse actual candidate caller evidence, not the historical archive hash.
    caller=Path(v353['work'])/'optional-callers.json'
    require(sha(caller)==v353['reports']['optional-callers.json'],'optional callers')
    callers=json.loads(caller.read_text())
    require(callers['counts']['passed']==102 and callers['counts']['failed']==0,'optional caller results')
    for n,h in v353['tool_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    allrows=[];failures=[];current_forms=Counter();new=set();unjoined=set()
    for i,r in enumerate(v353['archive_rows']):
        name=r['archive'];d=w/('%02d'%i);d.mkdir(exist_ok=a.audit)
        try:
            require(sha(lib/name)==r['candidate_sha256'],'current candidate archive')
            arc=O['archive'](lib/name)
            srcdir=Path(v353['work'])/('raw' if name.startswith('raw72/') else 'native')
            # Only exact matches count. Includes formatter sharing in v3.
            matches=[]
            for j,s in enumerate(sorted(srcdir.glob('*.s'))):
                q=d/('%02d'%j);q.mkdir(exist_ok=a.audit);obj=q/'ordinary.dobj';tr=q/'trace.dobj'
                if not a.audit:run([prefix/'bin/das','-F','-C','-O',obj,s],q/'ordinary.log')
                o=O['object_data'](O['words'](obj))
                offs=[off for off,b in arc['members'].items() if o==b]
                if not offs:continue
                if not a.audit:run([trace,'-F','-C','-O',tr,s],q/'trace.log')
                require(sha(obj)==sha(tr),'observer output')
                kinds,rw=T['trace'](q/'trace.log',o['text']+o['data'])
                require('I' not in kinds[len(o['text']):],'DATA instruction')
                forms=F['form_counts'](o,kinds[:len(o['text'])],o['text'],False)
                for off in offs:matches.append(dict(offset=off,source=str(s),source_sha256=sha(s),object_sha256=sha(obj),trace_sha256=sha(q/'trace.log'),artifact=str(q),rewrites=rw,forms=F['pairs'](forms),instructions=sum(forms.values())))
            unique={r['offset']:r for r in matches}
            require(set(unique)==set(arc['members']),'member coverage '+str(set(arc['members'])-set(unique)))
            require(all(r['forms']==unique[r['offset']]['forms'] for r in matches),'ambiguous classification')
            forms=Counter()
            for r in unique.values():forms.update({tuple(f):n for f,n in r['forms']})
            add=set(forms)-known;gaps=set(forms)-known-ledger-linked-dyn
            current_forms.update(forms);new.update(add);unjoined.update(gaps)
            allrows.append(dict(archive=name,sha256=sha(lib/name),members=list(unique.values()),forms=len(forms),new_unlinked_forms=[list(f) for f in sorted(add)],not_in_existing_form_sets=[list(f) for f in sorted(gaps)]))
            print(name,len(unique),'members',len(forms),'forms',len(add),'new',len(gaps),'without form join',flush=True)
        except Exception as e:
            failures.append(dict(archive=name,error=str(e)))
            print(name,'FAIL',str(e),flush=True)
    report=dict(schema='gcc-pdp6-runtime-delta-v582',rows=allrows,failures=failures,work=str(w),
                script_sha256=sha(Path(__file__)),compiler_sha256=dep['compiler_sha256'],
                trace_sha256=sha(trace),trace_source_sha256=sha(src),
                candidate_caller_report_sha256=sha(caller),
                members=sum(len(r['members']) for r in allrows),forms=len(current_forms),
                new_forms=[list(f) for f in sorted(new)],unjoined_forms=[list(f) for f in sorted(unjoined)],
                scope='Unlinked exact member and instruction provenance; not an exact linked timing qualification.',
                source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',report['members'],report['forms'],len(new),len(unjoined),failures,flush=True)

if __name__=='__main__':main()
