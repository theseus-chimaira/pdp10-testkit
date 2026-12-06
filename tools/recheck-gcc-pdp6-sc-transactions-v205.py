#!/usr/bin/env python3
"""Bind the SCmode transaction evidence to the cost-admission repair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-ELEMENT-FINAL-20261206-V204C.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-sc-transactions-v205.py'))
sha,require,L,inspect=(V[k] for k in ('sha','require','L','inspect'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','semantic','prior-grid','prior-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    sem=json.loads(a.semantic.read_text())
    grid=json.loads(a.prior_grid.read_text())
    require(sem['parent_sha256']==grid['parent_sha256']==sha(PARENT),'parent identity')
    require(grid['cc1_sha256']==sem['cc1_sha256']['old']==prior['driver_selection']['cc1'],
            'original compiler identity')
    require(grid['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-sc-transactions-v205.py'),
            'grid script identity')
    for n,h in sem['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for n,h in grid['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'fixture drift '+n)
    for n,h in grid['observer']['input_sha256'].items():
        require(sha(ROOT.parent/n)==h,'observer input drift '+n)
    obs=a.prior_work/'observer'
    for name,key in (('apr-batch-core-v1.c','generated_cpu_sha256'),
                     ('batch-watch-v202.c','adapter_sha256'),
                     ('pdp6-aap-watch-v202','observer_sha256')):
        require(sha(obs/name)==grid['observer'][key],'observer artifact drift '+name)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin'
    require(sha(lib/'cc1')==sem['cc1_sha256']['candidate'],'candidate identity')
    for n,h in prior['tools_sha256'].items():
        require(sha(bin/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():
        require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    require(len(grid['rows'])==16,'profile domain')
    def task(row):
        bits,arch,opt=(row[k] for k in ('bits','arch','opt'))
        name='%d-%s-%s'%(bits,arch,opt)
        old=a.prior_work/name
        d=a.work/name;d.mkdir()
        for filename,key in (('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),
                ('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),
                ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),
                ('simh.log','simh_log_sha256'),('watch.log','trace_sha256'),
                ('watch-negative.log','negative_trace_sha256')):
            require(sha(old/filename)==row[key],'historical artifact drift '+filename)
        require((old/'oracle.c').read_text()==V['source'](),'derived source drift')
        addr={s:int(v,8) for s,v in (l.split() for l in (old/'guest.map').read_text().splitlines())}
        require([[list(x) for x in group] for group in inspect(old/'watch.log',addr,False)]
                ==row['groups'],'original transaction groups')
        try:inspect(old/'watch-negative.log',addr,False)
        except ValueError:pass
        else:raise ValueError('negative trace accepted')
        f=d/'oracle.c';f.write_bytes((old/'oracle.c').read_bytes())
        cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
             '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
             f,'-o',d/'oracle.s']
        L['run'](cmd,d/'compile.log',env)
        require(sha(d/'oracle.s')==row['assembly_sha256'],'SCmode assembly changed')
        print('PASS retained',name,flush=True)
        return dict(bits=bits,arch=arch,opt=opt,input_sha256=sha(f),
                    assembly_sha256=sha(d/'oracle.s'),original_artifacts=row)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(task,grid['rows']))
    report=dict(schema='gcc-pdp6-sc-transactions-recheck-v205a',
                parent_sha256=sha(PARENT),semantic_sha256=sha(a.semantic),
                prior_grid_sha256=sha(a.prior_grid),script_sha256=sha(Path(__file__)),
                cc1_sha256=sem['cc1_sha256']['candidate'],rows=rows,
                retained_guest_runs=32,retained_trace_runs=16,
                retained_intervals=256,retained_sc_intervals=128,
                retained_negative_controls=16)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 identical SCmode assemblies; all transaction evidence retained')


if __name__=='__main__':
    main()
