#!/usr/bin/env python3
"""Rebind only changed images in the v350/v351 packed request matrices."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
C = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-compat-v169.py'))
require = C['require']
ANCHORS = {
    'PDP6-GCC-PHASE-G-SC-REQUESTS-20261208-V350.json': '5fcd56c9ac68951e3cac3d181371ef17d9946afda470f75904849b2735f8d612',
    'PDP6-GCC-PHASE-G-PACKED-REQUESTS-20261208-V351.json': 'efc38b4f1c54b0e65f06ce8599051448bf8e32e1176c84f7f728987b5c6da348',
    'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json': '09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
}
SPECS = {
    'root': ('gcc-sc-static-v206.9FO7K1gx/grid-v206/observer', '206', 'test-gcc-pdp6-sc-root-transactions-v206.py'),
    'scalar': ('gcc-packed-scalar-v202.KLHQL5us/watch-v202a-r2', '202', 'test-gcc-pdp6-packed-transactions-v202.py'),
    'wide': ('gcc-packed-width-v203.iNo9d35x/watch-v203a', '202', 'test-gcc-pdp6-packed-wide-transactions-v203.py'),
    'sc': ('gcc-packed-sc-v205.BqNSuPN2/grid-v205/observer', '202', 'test-gcc-pdp6-sc-transactions-v205.py'),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('prefix', 'delta', 'work', 'output'):
        p.add_argument('--' + k, type=Path, required=True)
    a = p.parse_args(); w = a.work.resolve(); w.mkdir(); prefix = a.prefix.resolve()
    def load(f, h):
        require(sha(f) == h, 'anchor ' + str(f)); return json.loads(Path(f).read_text())
    root, packed, natural = [load(M / n, h) for n, h in ANCHORS.items()]
    delta = load(a.delta, '73b16e37a3006c5a10f2cbf478a43761af73d79c131bf8999a52b425bc143e88')
    rows = {r['cell']: r for r in delta['rows']}
    require(delta['counts'] == {'FRESH_PASS':620, 'RETAINED':304}, 'delta completion')
    old = load(Path(natural['work']) / 'linked.json', natural['reports']['linked.json'])
    oldrows = {r['cell']: r for r in old['rows']}
    sr = load(Path(root['work']) / 'sc.json', root['report_sha256'])
    pr = load(Path(packed['work']) / 'packed.json', packed['report_sha256'])
    require(len(sr['rows']) == len(pr['rows']) == 48, 'matrix extent')
    tmp = Path.home() / 'tmp'; clean = a.delta.parent / 'prefix-v354'
    def bind():
        for k, h in delta['tool_sha256'].items(): require(sha(prefix / 'bin' / k) == sha(clean / 'bin' / k) == h, 'tool ' + k)
        for k, h in delta['installed_sha256'].items():
            require(sha(prefix / k) == h, 'installed ' + k)
            require(sha(clean / k) == (delta['clean_cc1_sha256'] if k.endswith('/cc1') else h), 'candidate ' + k)
    bind(); env = dict(os.environ, PDP10_PREFIX=str(clean), TMPDIR=os.environ.get('TMPDIR') or str(tmp))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'): env.pop(k, None)
    jobs = [('root', r) for r in sr['rows']] + [(r['kind'], r) for r in pr['rows']]
    observers = {}
    for kind, (base, ver, script) in SPECS.items():
        meta = root['observer'] if kind == 'root' else packed['observers'][kind]
        d = tmp / base; exe = d / ('pdp6-aap-watch-v' + ver)
        for k, h in meta['input_sha256'].items(): require(sha(ROOT.parent / k) == h, 'observer input ' + k)
        for f, k in [('apr-batch-core-v1.c','generated_cpu_sha256'), ('batch-watch-v'+ver+'.c','adapter_sha256'), (exe.name,'observer_sha256')]: require(sha(d / f) == meta[k], 'observer ' + f)
        observers[kind] = (exe, runpy.run_path(str(ROOT / 'tools' / script)), sha(ROOT / 'tools' / script))
    def task(j):
        kind, r = j; cell = r['cell']; x = rows[cell]; o = oldrows[cell]; d = w / cell; d.mkdir()
        require(x['source_sha256'] == o['source_sha256'] and x['old_image_sha256'] == o['image_sha256'] == r['image_sha256'] and x['old_map_sha256'] == o['map_sha256'] == r['map_sha256'], 'prior identity ' + cell)
        # Prior report is immutable; only an exact image/map may retain it.
        if x['image_sha256'] == r['image_sha256'] and x['map_sha256'] == r['map_sha256']:
            return dict(cell=cell, status='RETAINED', intervals=r['intervals'], requests=r['requests'], negative_controls=0)
        require(x['status']=='FRESH_PASS', 'new image not executed ' + cell)
        src = a.delta.parent / 'natural-delta' / cell
        require(all(sha(src / f) == x[k] for f, k in [('guest.dxr','image_sha256'), ('guest.map','map_sha256'), ('oracle.dobj','object_sha256'), ('oracle.c','source_sha256')]), 'current artifact ' + cell)
        addr = {s:int(v,8) for s,v in (l.split() for l in (src/'guest.map').read_text().splitlines())}
        require(C['verify_logs'](src,addr,0)==x['logs'], 'current ordinary result')
        if kind == 'root': key=cell.removeprefix('sc-root-'); prior=Path(root['work'])/'audit'/key
        else:
            key=cell.removeprefix('sc-dynamic-') if kind=='sc' else '-'.join(cell.split('-')[2:5]); prior=Path(packed['work'])/'audit'/kind/key
        require(sha(prior/'watch.log')==r['trace_sha256'] and sha(prior/'batch.txt')==r['batch_sha256'], 'prior observer artifacts')
        batch=(prior/'batch.txt').read_text().splitlines(); require(batch[0]=='P10RUN_BATCH_V1' and len(batch)==7,'batch shape'); batch[1]=str(src/'guest.dxr');batch[5:]=['%o'%addr[k] for k in ('__test_exit','fail_id')]; (d/'batch.txt').write_text('\n'.join(batch)+'\n')
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase'])
        if kind=='root': e['WATCH206_P']='%o'%addr.get('watch_parameter',0)
        exe, oracle, _=observers[kind]; log=d/'watch.log'
        with log.open('wb') as f: subprocess.run([exe,d/'batch.txt'],env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        t=log.read_text();require('P10RUN_STOP_V1 HALT' in t and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in t for i,k in enumerate(('__test_exit','fail_id'))),'result markers '+cell)
        def inspect(f):
            if kind=='root': return oracle['inspect'](f,addr,r['kind'])
            if kind=='wide': return oracle['inspect'](f,addr)
            return oracle['inspect'](f,addr,False)
        groups=inspect(log); events=[g['events'] for g in groups] if kind=='root' else groups
        require(len(groups)==r['intervals'] and sum(map(len,events))==r['requests'],'request extent '+cell)
        lines=t.splitlines();i=next(i for i,l in enumerate(lines) if l.startswith('WATCH202 ') and int(l.split()[1],8)==addr['phase']);target=events[0][0][0];bad=d/'extra-read.log';bad.write_text('\n'.join(lines[:i+1]+['WATCH202 %06o 1 0'%target]+lines[i+1:])+'\n')
        try: inspect(bad)
        except ValueError: pass
        else: raise ValueError('extra read accepted '+cell)
        print('PASS',cell,flush=True)
        return dict(cell=cell,status='FRESH_PASS',kind=kind,intervals=len(groups),requests=sum(map(len,events)),groups=groups,trace_sha256=sha(log),batch_sha256=sha(d/'batch.txt'),negative_sha256=sha(bad),negative_controls=1,image_sha256=x['image_sha256'],map_sha256=x['map_sha256'])
    with ThreadPoolExecutor(max_workers=4) as pool: result=list(pool.map(task,jobs))
    bind();counts=dict(Counter(r['status'] for r in result));report=dict(schema='gcc-pdp6-request-delta-v355',parent_sha256=ANCHORS,delta_sha256=sha(a.delta),script_sha256=sha(__file__),oracle_sha256={k:v[2] for k,v in observers.items()},rows=result,counts=counts,intervals=sum(r['intervals'] for r in result),requests=sum(r['requests'] for r in result),negative_controls=sum(r['negative_controls'] for r in result),classification_changed=False,full_context_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',counts,report['intervals'],report['requests'],report['negative_controls'],flush=True)


if __name__=='__main__': main()
