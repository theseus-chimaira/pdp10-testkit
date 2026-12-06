#!/usr/bin/env python3
"""Join current V4 host replay to exact prior guest identities and price forms."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
V,O,T,sha,require=F['V'],F['O'],F['T'],F['sha'],F['require']
PARENT=M/'PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','runtime-report','host-report','host-work','frame-work','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir();prior=load(PARENT);rr=load(a.runtime_report);h=load(a.host_report)
    require(h['runtime_report_sha256']==sha(a.runtime_report) and h['parent_sha256']==rr['parent_sha256']==sha(PARENT),'parent identity')
    require(h['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-host-rebind-v221.py'),'host script identity')
    def check():
        for n,s in h['source_sha256'].items():require(sha(ROOT.parent/n)==s,'source drift '+n)
        for n,s in h['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==s,'tool drift '+n)
        for n,s in rr['archive_sha256'].items():require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/n)==s,'archive drift '+n)
        require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==rr['driver_selection']['cc1'],'cc1 drift')
    check()
    scan=load(M/'PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json');replay=load(M/'PDP6-GCC-FRAME-REPAIR-REPLAY-20261206-V220B.json')
    old208=load(M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json');ledger=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz';require(sha(ledger)==old208['manifests'][ledger.name],'v208 ledger');raw=gzip.decompress(ledger.read_bytes());require(hashlib.sha256(raw).hexdigest()==old208['emitted_uncompressed_sha256'],'raw ledger');old=json.loads(raw);del raw
    refs={r['configuration']:r for r in old['rows']};del old
    change={r['cell']:r for r in replay['rows']};require(len(refs)==924 and len(change)==80,'old grid')
    current={r['cell']:r for r in h['natural_rows']};require(set(current)==set(refs),'current grid')
    # Independently bind every unchanged image to the exact previous
    # cell, including selected members, map and both guest logs.
    oldrows={}
    for r in load(M/V['MAIN'])['rows']:
        ver=r['artifact_origin'];n='%s%d-%s-%s-%s'%('' if ver.endswith('-extra') else 'candidate-',r['bits'],r['arch'],r['opt'],Path(r['fixture']).stem);oldrows['main-'+n]=r
    for n,b,tag in V['EXTRA']:
        for r in load(M/n)['rows']:
            ident=('%s-'%r['kind'] if 'kind' in r else '')+'%d-%s-%s'%(r['bits'],r['arch'],r['opt']);oldrows[tag+'-'+ident]=r
    require(set(oldrows)==set(refs),'natural artifact domain')
    for r in scan['natural_rows']:
        n=r['cell'];q=current[n];b=change.get(n,oldrows[n]);d=Path(r['origin']) if r['identical'] else a.frame_work/'changed-v220b'/n
        for fn,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(d/fn)==b[k],'guest artifact '+n+' '+fn)
        for k in ('object_sha256','image_sha256','map_sha256','selected'):require(q[k]==b[k],'exact cell replay '+n+' '+k)
        if r['identical']:
            require(q['image_sha256']==refs[n]['image_sha256'] and q['object_sha256']==refs[n]['object_sha256'],'v208 image binding '+n)
            require(q['forms']==refs[n]['forms'],'unchanged forms '+n)
    print('PASS 924 exact original/current guest identities',flush=True)
    # Recompile the current v116 natural hook sources under the same
    # compiler and V4 assembler; include their unlinked forms explicitly.
    f219=load(M/'PDP6-GCC-FLOATING-REBIND-20261206-V219.json');hooks=Path((a.frame_work/'hooks-v220b.log').read_text().splitlines()[0].split('Evidence: ')[1]);require(sha(hooks/'hooks-v116.json')==f219['hook_results_sha256'],'hook result identity')
    trace=a.host_work/'trace-v221';require(sha(trace)==h['trace_binary_sha256'],'trace identity');env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    hookrows=[];unlinked=Counter();oldhooks={r['cell']:r for r in f219['hook_rows']}
    for r in load(hooks/'hooks-v116.json'):
        if r['arch']=='ka10':continue
        n='%s-%s-%s-%d'%(r['arch'],r['tune'],r['opt'],r['bits']);d=a.work/n;d.mkdir();src=hooks/n/'natural-v116.c';asm=d/'natural-v116.s';obj=d/'natural-v116.dobj';old=oldhooks[n]
        require(sha(src)==old['source_sha256'],'hook source')
        subprocess.run([a.prefix/'bin/pdp10-dec-none-gcc','-march='+r['arch'],'-mtune='+r['tune'],'-'+r['opt'],'-mlong-long-%dbit'%r['bits'],'-S',src,'-o',asm],env=env,check=True,timeout=60)
        require(sha(asm)==sha(hooks/n/asm.name),'current hook assembly')
        subprocess.run([a.prefix/'bin/das','-c','-o',obj,asm],env=env,check=True,timeout=60);oh=sha(obj)
        log=d/'trace.log'
        with log.open('wb') as out:subprocess.run([trace,'-c','-o',obj,asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==oh,'trace changed object');o=O['object_data'](O['words'](obj));ks,_=T['trace'](log,o['text']+o['data']);require('I' not in ks[len(o['text']):],'instruction in DATA');fs=F['form_counts'](o,ks[:len(o['text'])],o['text'],False);unlinked.update(fs)
        same=sha(asm)==old['assembly_sha256'];
        if same:require(oh==old['object_sha256'] and sha(log)==old['trace_sha256'],'old hook object/trace drift')
        hookrows.append(dict(cell=n,assembly_sha256=sha(asm),object_sha256=oh,trace_sha256=sha(log),forms=F['pairs'](fs),old_assembly_equal=same))
    require(len(hookrows)==14,'hook object count')
    old217=load(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json');final217=load(M/'PDP6-GCC-PRICE-LEDGER-FINAL-20261206-V217.json');require(sha(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json')==final217['manifests']['PDP6-GCC-PRICE-LEDGER-20261206-V217.json'],'price ledger identity')
    oldforms={tuple(r['form']):r for r in old217['forms']};supp={tuple(r['form']):r for r in f219['forms']};linked=Counter({tuple(f):n for f,n in h['forms']});forms=[]
    for f in sorted(set(linked)|set(unlinked)):
        r=dict(form=list(f),linked_and_runtime_instances=linked[f],hook_unlinked_instances=unlinked[f])
        if f in oldforms:
            old=oldforms[f];r.update(status='retained-bounded-policy',classification=old['classification'],family=old['family'],policy=old['policy'],evidence=old['evidence'],sample_selector=old.get('sample_selector'))
        elif f in supp:r.update(status='pending-v219-form',prior_status=supp[f]['status'],evidence=supp[f]['evidence'],policy=supp[f]['policy'])
        else:r.update(status='pending-new-form',family=V['family'](int(f[0],8)))
        forms.append(r)
    counts=Counter(r['status'] for r in forms);check()
    report=dict(schema='gcc-pdp6-form-rebind-v221',parent_sha256=sha(PARENT),host_report_sha256=sha(a.host_report),script_sha256=sha(Path(__file__)),natural_cells=924,hook_rows=hookrows,forms=forms,counts=dict(counts),removed_old_forms=[list(x) for x in sorted(set(oldforms)-set(linked)-set(unlinked))],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(forms),'current forms',dict(counts),flush=True)


if __name__=='__main__':main()
