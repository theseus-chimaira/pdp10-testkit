#!/usr/bin/env python3
"""Replay exact historical printer cases using the v258 compiler.

Verify historical inputs and machine objects through the manifest chain.
Run the original GDB probes without changing their selected operands.
Identical current encoded objects retain the bounded machine evidence;
this does not certify general RTL recognition or sequence timing.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = 'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
PARENT_SHA = '7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3'
SPECS = {
    'count': (237, 'COUNT-CONTEXT-REBIND', 'REBIND-FINAL', 'count-v237'),
    'logic': (238, 'LOGIC-CONTEXT', 'LOGIC-CONTEXT-FINAL', 'run-r2-v238'),
    'movement': (239, 'MOVE-ARITH', 'MOVE-ARITH-FINAL', 'run-r2-v239'),
    'special': (242, 'SPECIAL-CONTEXT', 'SPECIAL-CONTEXT-FINAL', 'run-r5-v242'),
    'scalar': (243, 'SCALAR-MASK', 'SCALAR-MASK-FINAL', 'run-r2-v243'),
    'floating': (244, 'FP-CONTEXT', 'FP-CONTEXT-FINAL', 'run-r3-v244'),
    'control': (245, 'CONTROL-STACK', 'CONTROL-STACK-FINAL', 'run-r2-v245'),
    'compare': (246, 'COMPARE-SEQUENCE', 'COMPARE-SEQUENCE-FINAL', 'run-r4-v246'),
    'minmax': (247, 'MINMAX-SEQUENCE', 'MINMAX-SEQUENCE-FINAL', 'run-v247'),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def manifest(tag, version):
    return 'PDP6-GCC-%s-20261206-V%d.json' % (tag, version)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix', type=Path, required=True)
    ap.add_argument('--family', choices=SPECS, required=True)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args()
    require(sha(M/PARENT) == PARENT_SHA, 'v258 anchor')
    p = load(M/PARENT)
    version, tag, final_tag, folder = SPECS[a.family]
    ancestry = dict(p['manifest_sha256'])
    # v249 binds v240, whose parent chain contains the three earlier matrices.
    prev = load(M/manifest('DIV-LITERAL-FINAL', 240))
    require(sha(M/manifest('DIV-LITERAL-FINAL', 240)) ==
            ancestry[manifest('DIV-LITERAL-FINAL', 240)], 'v240 identity')
    for v, t in ((239, 'MOVE-ARITH-FINAL'), (238, 'LOGIC-CONTEXT-FINAL'),
                 (237, 'REBIND-FINAL')):
        name = manifest(t, v)
        require(sha(M/name) == prev['parent_sha256'], 'ancestor ' + name)
        ancestry[name] = sha(M/name)
        prev = load(M/name)
    f = manifest(final_tag, version)
    require(sha(M/f) == ancestry[f], 'family checkpoint')
    parent = load(M/f)
    r = manifest(tag, version)
    require(sha(M/r) == parent['manifests'][r], 'family report')
    report = load(M/r)
    lib = a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    cc = lib/'cc1'
    das = a.prefix/'bin/das'
    require(sha(cc) == p['cc1_sha256'] and
            sha(das) == p['tools_sha256']['das'], 'compiler/assembler')
    gdb = Path(shutil.which('gdb')).resolve()
    # The newer reports record source identities rather than a top-level
    # debugger hash; the original debugger is bound by the v237 report.
    reference = load(M/manifest('COUNT-CONTEXT-REBIND', 237))
    require(sha(M/manifest('COUNT-CONTEXT-REBIND', 237)) ==
            load(M/manifest('REBIND-FINAL', 237))['manifests'][
                manifest('COUNT-CONTEXT-REBIND', 237)], 'debugger anchor')
    require(sha(gdb) == reference['gdb_sha256'], 'debugger identity')
    old = Path(parent['private_work'])/folder
    w = a.work
    w.mkdir()
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'DAS_SCRATCH'):
        env.pop(n, None)

    def replay(pr):
        name = pr['profile']
        d, src = w/name, old/name
        d.mkdir()
        script = 'probe.gdb' if 'script_sha256' in pr else 'printer.gdb'
        script_hash = pr.get('script_sha256', pr.get('gdb_script_sha256'))
        count = pr.get('cases', pr.get('printer_cases'))
        require(sha(src/script) == script_hash and
                sha(src/'printer.s') == pr['printer_sha256'] and
                sha(src/'probe.dobj') == pr['object_sha256'], 'old artifacts '+name)
        script_text = (src/script).read_text()
        line = next(l for l in script_text.splitlines() if l.startswith('cases='))
        cases = ast.literal_eval(line[6:])
        require(len(cases) == count and
                all(x['code'] not in (7,9,135,136,274) and
                    (version>=242 or (x['code'],x['alt'])!=(184,2))
                    for x in cases),
                'changed template in retained probe '+name)
        for n in (script, 'seed.c'):
            shutil.copyfile(src/n, d/n)
        with (d/'gdb.log').open('xb') as log:
            subprocess.run([gdb, '-nx', '-batch', '-x', script, cc],
                           cwd=d, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=600)
        txt = (d/'gdb.log').read_text()
        require('exited normally' in txt and 'Python Exception' not in txt
                and 'Traceback' not in txt, 'debugger completion '+name)
        require(re.findall(r'^PRINT_DONE (\d+)$',txt,re.M) == [str(count)],
                'case completion '+name)
        expected = ['PRINT %d %d %d' % (i, c['code'], c['alt'])
                    for i,c in enumerate(cases)]
        require([l for l in txt.splitlines() if l.startswith('PRINT ')] ==
                expected, 'case identity '+name)
        oldlog = (src/'gdb.log').read_text()
        require([l for l in txt.splitlines() if l.startswith('METADATA ')] ==
                [l for l in oldlog.splitlines() if l.startswith('METADATA ')],
                'metadata results '+name)
        require(sha(d/'seed.s') == sha(src/'seed.s') ==
                pr.get('seed_sha256',sha(src/'plain.s')), 'seed output '+name)
        require(sha(d/'printer.s') == pr['printer_sha256'], 'printed bytes '+name)
        wrapped = 'wrapped.s' if (src/'wrapped.s').exists() else 'assembled.s'
        original = (src/wrapped).read_bytes()
        printer = (src/'printer.s').read_bytes()
        # Control-flow probes define a label after the printed text.
        # Regenerate the wrapper, using the actual fresh label identity.
        if a.family == 'control':
            labels = re.findall(r'^LABEL (\d+)$',txt,re.M)
            require(len(labels)==1 and labels==re.findall(
                r'^LABEL (\d+)$',oldlog,re.M),'label identity '+name)
            header=b'.text\n'
            footer=('%%L%d:\n .word 01100\n'%int(labels[0])).encode('ascii')
        elif a.family in ('count','logic','movement'):
            header=b'.text\n.globl probe\nprobe:\n'
            footer=b''
        else:
            header=b'.text\n'
            footer=b''
        require(original==header+printer+footer,'wrapper contract '+name)
        (d/wrapped).write_bytes(header+(d/'printer.s').read_bytes()+footer)
        subprocess.run([das, '-c', '-o', d/'probe.dobj', d/wrapped],
                       env=env, check=True, timeout=60)
        require(sha(d/'probe.dobj') == pr['object_sha256'], 'encoded object '+name)
        print('PASS',a.family,name,count,flush=True)
        return dict(profile=name,cases=count,script_sha256=script_hash,
                    printer_sha256=sha(d/'printer.s'),
                    object_sha256=sha(d/'probe.dobj'),
                    seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log'),
                    path_ids=sorted({x['id'] for x in cases}))

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        rows = list(ex.map(replay,report['profiles']))
    require(len(rows) == len(report['profiles']) == 4,'profile domain')
    require(sha(cc) == p['cc1_sha256'] and sha(das) == p['tools_sha256']['das'],
            'final identities')
    result = dict(schema='gcc-pdp6-static-replay-v259', family=a.family,
                  parent_sha256=PARENT_SHA, cc1_sha256=sha(cc),
                  source_report=r, source_report_sha256=sha(M/r),
                  source_checkpoint=f, source_checkpoint_sha256=sha(M/f),
                  script_sha256=sha(__file__), profiles=rows,
                  cases=sum(x['cases'] for x in rows),
                  path_ids=sorted({i for x in rows for i in x['path_ids']}),
                  source_complete=False,deployment_ready=False,
                  new_guest_runs=0)
    with a.output.open('x',encoding='ascii') as out:
        json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',a.family,result['cases'],'printer cases',
          len(result['path_ids']),'paths',flush=True)


if __name__ == '__main__':
    main()
