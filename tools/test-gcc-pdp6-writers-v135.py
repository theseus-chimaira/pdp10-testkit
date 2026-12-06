#!/usr/bin/env python3
"""Replay executable trampoline, operand and data writer regressions.

Require identical assembly and DOBJ bytes before executing the candidate.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = (('pdp10-nested-trampoline-call-v1', False, False),
            ('pdp10-nested-closure-calls-v1', False, False),
            ('gcc-trampoline-preserve-v60r', False, True),
            ('gcc-static-label-diff-v61c', False, False),
            ('global_packed_init_copy_more', True, False),
            ('pdp10-large-index-relocation-v1', False, False),
            ('gcc-wide-literal-words-v1', False, False))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix', 'prefix', 'work'):
        p.add_argument('--'+arg, type=Path, required=True)
    a = p.parse_args(); work = a.work.resolve(); work.mkdir(parents=True, exist_ok=False)
    prefixes = {'before': a.old_prefix.resolve(), 'after': a.prefix.resolve()}
    support = [ROOT/'support'/n for n in ('crt0.s', 'crt0-upstream-v1.s', 'exit-v1.s', 'abort-v1.s')]
    helper = ROOT/'tests/semantic/regression/gcc-trampoline-preserve-caller-v60r.s'
    cc1 = lambda p: p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    parent = json.loads((ROOT/'manifests/PDP6-GCC-AOS-SHIFT-REBASE-20261204-V134.json').read_text())
    if sha(cc1(prefixes['before'])) != parent['cc1_sha256'] or sha(cc1(prefixes['after'])) == parent['cc1_sha256']:
        raise ValueError('wrong compiler pair')
    def run(task):
        (name, owns, extra), bits, arch, opt = task
        d = work/('%s-%d-%s-%s' % (name, bits, arch, opt)); d.mkdir()
        src = ROOT/'tests/semantic/regression'/(name+'.c'); abi = '-mlong-long-%dbit' % bits
        r = dict(name=d.name, fixture=name, source_sha256=sha(src), status='FAIL', checks=[], output={})
        with (d/'run.log').open('w') as log:
            try:
                for tag, prefix in prefixes.items():
                    out = d/tag; out.mkdir(); asm = out/'test-v135.s'; obj = out/'test-v135.dobj'
                    env = dict(os.environ, PDP10_PREFIX=str(prefix))
                    subprocess.run([prefix/'bin/pdp10-dec-none-gcc', '-I'+str(ROOT/'support/gcc'), '-I'+str(ROOT/'support/common'), '-march='+arch, abi, '-'+opt, '-S', src, '-o', asm], env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=40)
                    subprocess.run([prefix/'bin/pdp10-dec-none-as', '-c', '-o', obj, asm], env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=40)
                    r['output'][tag] = dict(assembly=sha(asm), object=sha(obj))
                if r['output']['before'] != r['output']['after']:
                    raise ValueError('assembly or object differs')
                prefix = prefixes['after']; env = dict(os.environ, PDP10_PREFIX=str(prefix))
                for emu in ('aap', 'simh'):
                    cmd = [prefix/'bin/p10run', '--machine', 'pdp6', '--emulator', emu, '--gcc-extra', abi, '--gcc-extra', '-march='+arch, '--mode', 'deposit', '--exec-mode', 'step', '--step-limit', '10000000', '--timeout', '30', '--workdir', d/emu, '--name', 'writers-v135', '--expect', '__test_exit=0', '--expect', 'fail_id=0']
                    subprocess.run(cmd+[support[0 if owns else 1], d/'after/test-v135.s']+([helper] if extra else [])+support[2:], env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45)
                    r['checks'].append(emu)
                r['status'] = 'PASS'
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError) as exc:
                r['error'] = str(exc)
        print(r['name'], r['status'], flush=True); return r
    tasks = list(itertools.product(FIXTURES, (71,72), ('base','pdp6'), ('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, tasks))
    tools = {tag:{f.name:sha(f) for f in [cc1(p)]+[p/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]} for tag,p in prefixes.items()}
    evidence = dict(schema='gcc-pdp6-writers-replay-v135', tool_sha256=tools, test_sha256=sha(Path(__file__)), support_sha256={str(f.relative_to(ROOT)):sha(f) for f in support+[helper]}, results=results)
    with (work/'results-v135.json').open('x',encoding='ascii') as f:
        json.dump(evidence,f,indent=2,sort_keys=True); f.write('\n')
    print('%d/%d cells; %d guest checks' % (sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
