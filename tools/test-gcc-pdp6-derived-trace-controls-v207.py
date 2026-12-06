#!/usr/bin/env python3
"""Replay prior injected producers to validate the v207 trace."""
import argparse
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json'
COMPILER=M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json'
TRACE=ROOT/'tools/gcc-pdp6-derived-trace-v207.gdb.py'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-derived-provenance-v207.py'))
sha,require=V['sha'],V['require']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','split-work','derived-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    compiler=json.loads(COMPILER.read_text())
    require(sha(COMPILER)==prior['parent_sha256'],'compiler ledger')
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(cc1)==prior['driver_selection']['cc1'],'compiler identity')
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():require(sha(cc1.parent/n)==h,'archive drift '+n)
    split=M/'PDP6-GCC-PACKED-SPLIT-INJECTION-20261206-V200B.json'
    split_final=json.loads((M/'PDP6-GCC-PACKED-SPLIT-FINAL-20261206-V200B.json').read_text())
    require(sha(split)==split_final['manifests'][split.name],'split manifest identity')
    sj=json.loads(split.read_text())
    sr=next(x for x in sj['rows'] if (x['version'],x['bits'],x['arch'],x['opt'])==('candidate',71,'pdp6','O2'))
    recheck=M/'PDP6-GCC-PACKED-PRICE-INJECTION-RECHECK-20261206-V205A.json'
    require(sha(recheck)==compiler['manifests'][recheck.name],'recheck identity')
    rj=json.loads(recheck.read_text())
    require(rj['cc1_sha256']==sha(cc1),'recheck compiler')
    rr=next(x for x in rj['rows'] if x['configuration']=='split-candidate-71-pdp6-O2')
    require(rr['prior_artifacts']==sr['artifacts'],'recheck artifacts')
    derived=M/'PDP6-GCC-SELECTOR-EMITTER-20261205-V185A.json'
    df=json.loads((M/'PDP6-GCC-SELECTOR-FINAL-20261205-V185A.json').read_text())
    require(sha(derived)==df['manifests'][derived.name],'derived manifest identity')
    dj=json.loads(derived.read_text())
    require(sha(gdb)==dj['gdb_sha256']==sj['gdb_sha256'],'GDB identity')
    if not a.audit:a.work.mkdir()
    rows=[]
    for kind,old,script,artifacts,expected in (
        ('split',a.split_work,'inject.gdb',sr['artifacts'],24),
        ('derived',a.derived_work,'emit.gdb',
         {'probe.c':dj['emitter_source_sha256'],'emit.gdb':dj['emitter_script_sha256'],
          'probe.s':dj['emitted_assembly_sha256']},42)):
        d=a.work/kind
        for n,h in artifacts.items():require(sha(old/n)==h,'historical artifact '+n)
        script_text='source '+str(TRACE)+'\n'+(old/script).read_text()
        if not a.audit:
            d.mkdir()
            (d/'probe.c').write_bytes((old/'probe.c').read_bytes())
            (d/'control.gdb').write_text(script_text,encoding='ascii')
            with (d/'control.log').open('wb') as log:
                subprocess.run([gdb,'-nx','-batch','-x',d/'control.gdb',cc1],cwd=d,
                               stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
        require(sha(d/'probe.c')==artifacts['probe.c'] and
                (d/'control.gdb').read_text()==script_text,'control input')
        require(sha(d/'probe.s')==artifacts['probe.s'],'control assembly identity')
        txt=(d/'control.log').read_text()
        require('TRACE_ERROR' not in txt,'trace error')
        traces=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('TRACE ')]
        splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')]
        total=sum(x[-1] for x in traces)
        require(re.findall(r'^TRACE_DONE (\d+) 0$',txt,re.M)==[str(total)],'trace completion')
        if kind=='split':
            require(sum(x[-1] for x in splits)==expected and
                    all(x[0] in (9,18,27) and x[3]==0 for x in splits)
                    and total==48 and 'INJECT_DONE 24' in txt,'split positive control')
        else:
            require(not splits and total==expected and
                    all(x[11]==x[12]==1 and x[7]=='REG:2' for x in traces),'derived positive control')
            for n,k in (('oracle.s','oracle_sha256'),('oracle.dobj','object_sha256'),
                        ('guest.dxr','image_sha256'),('guest.map','map_sha256'),
                        ('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(old/n)==dj[k],'derived guest artifact '+n)
        rows.append(dict(kind=kind,positive_events=expected,emitter_calls=total,
                         script_sha256=sha(d/'control.gdb'),trace_log_sha256=sha(d/'control.log'),
                         assembly_sha256=sha(d/'probe.s'),trace_rows=traces,split_rows=splits))
    report=dict(schema='gcc-pdp6-derived-trace-controls-v207',parent_sha256=sha(PARENT),
                cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),
                trace_sha256=sha(TRACE),split_manifest_sha256=sha(split),
                split_recheck_sha256=sha(recheck),derived_manifest_sha256=sha(derived),
                rows=rows,new_guest_runs=0)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 24 early splits and 42 derived reconstructions; identical assembly')


if __name__=='__main__':main()
