#!/usr/bin/env python3
"""Focused comparison, live-loop-label and cyclic-JRST guard replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix', type=Path, required=True)
    ap.add_argument('--work', type=Path, required=True)
    args = ap.parse_args()
    p = args.prefix.resolve()
    w = args.work.resolve()
    w.mkdir(parents=True, exist_ok=False)
    gcc = p/'bin/pdp10-dec-none-gcc'
    runner = p/'bin/p10run'
    assembler = p/'bin/pdp10-dec-none-as'
    env = dict(os.environ, PDP10_PREFIX=str(p))
    fixtures = [('compare', 'tests/semantic/regression/gcc-pdp6-compare-v34.c'),
                ('loop', 'tests/semantic/regression/gcc_live_inner_loop_label_v1.c'),
                ('goto', 'tests/codegen/upstream-gcc/compile/goto-1.c')]

    def run(task):
        (kind, f), arch, opt = task
        d = w/('%s-%s-%s' % (kind, arch, opt))
        d.mkdir()
        src = ROOT/f
        asm = d/'test-v128.s'
        r = dict(fixture=f, source_sha256=sha(src), arch=arch, opt=opt,
                 status='FAIL', checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc, '-march='+arch, '-'+opt, '-S', src, '-o', asm],
                               env=env, stdout=log, stderr=subprocess.STDOUT,
                               check=True, timeout=30)
                r['assembly_sha256'] = sha(asm)
                if kind == 'goto':
                    obj = d/'test-v128.dobj'
                    subprocess.run([assembler, '-c', '-o', obj, asm], env=env,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   check=True, timeout=30)
                    r['checks'].append(dict(kind='assemble', status='PASS',
                                            object_sha256=sha(obj)))
                else:
                    crt = 'crt0.s' if kind == 'compare' else 'crt0-upstream-v1.s'
                    for emulator in ('aap', 'simh'):
                        cmd = [runner, '--machine', 'pdp6', '--emulator', emulator,
                               '--gcc-extra', '-march='+arch, '--mode', 'deposit',
                               '--exec-mode', 'step', '--step-limit', '1000000',
                               '--timeout', '30', '--workdir', d/emulator,
                               '--name', 'control-v128', '--expect', '__test_exit=0']
                        if kind == 'compare':
                            cmd += ['--expect', 'fail_id=0']
                        subprocess.run(cmd+[ROOT/'support'/crt, asm,
                                           ROOT/'support/exit-v1.s',
                                           ROOT/'support/abort-v1.s'], env=env,
                                       stdout=log, stderr=subprocess.STDOUT,
                                       check=True, timeout=40)
                        r['checks'].append(dict(kind=emulator, status='PASS'))
                r['status'] = 'PASS'
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                r['error'] = str(exc)
        print(d.name, r['status'], flush=True)
        return r

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, itertools.product(fixtures, ('base', 'pdp6'),
                                                        ('O2', 'Os'))))
    tool_names = ('pdp10-dec-none-gcc', 'pdp10-dec-none-as', 'dlink', 'p10run',
                  'pdp6', 'pdp6-aap', 'pdp6-aap-batch-v1')
    evidence = dict(schema='gcc-pdp6-control-guards-v128',
                    tool_sha256={n: sha(p/'bin'/n) for n in tool_names},
                    cc1_sha256=sha(p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'),
                    support_sha256={n: sha(ROOT/'support'/n) for n in
                                    ('crt0.s', 'crt0-upstream-v1.s', 'exit-v1.s', 'abort-v1.s')},
                    test_sha256=sha(Path(__file__)), results=results)
    (w/'results-v128.json').write_text(json.dumps(evidence, indent=2, sort_keys=True)+'\n',
                                      encoding='ascii')
    passed = sum(r['status']=='PASS' for r in results)
    print('%d/%d fixture configurations; %d individual checks' %
          (passed, len(results), sum(len(r['checks']) for r in results)), flush=True)
    return 0 if passed == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
