#!/usr/bin/env python3
"""Replay adjacent field/aggregate tests after the store_field unit fix.

Use the unchanged v139 compiler and physical word/value fixtures as
independent controls. Runtime checks are authoritative; assembly deltas
are retained, not treated as failures in themselves.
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
REG = ROOT / 'tests/semantic/regression'
FIXTURES = tuple(REG / name for name in (
    'gcc-bitfield-word-displacement-v59x.c',
    'gcc-indexed-bitfield-copy-v59z.c',
    'gcc-mixed-array-field-address-v1.c',
    'gcc-native-array-field-init-v1.c',
    'gcc-nested-constructors-v60y.c',
    'gcc-volatile-indexed-bitfields-v60a.c',
    'gcc-wide-bitfield-static-v60b.c',
    'gcc-wide-bitfield-words-v60b.c',
    'pdp10-volatile-short-offset-v1.c',
    'pdp10-packed-field-readback-v1.c',
))
SUPPORT = tuple(ROOT / 'support' / name for name in (
    'crt0-upstream-v1.s', 'exit-v1.s', 'abort-v1.s'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix', 'prefix', 'work'):
        parser.add_argument('--' + arg, type=Path, required=True)
    a = parser.parse_args()
    old, new, work = (p.resolve() for p in (a.old_prefix, a.prefix, a.work))
    work.mkdir(parents=True, exist_ok=False)
    cc1 = lambda p: p / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior = json.loads((ROOT / 'manifests/PDP6-GCC-MD-INVENTORY-20261205-V139.json').read_text())
    if sha(cc1(old)) != prior['cc1_sha256'] or sha(cc1(new)) == sha(cc1(old)):
        raise ValueError('wrong compiler pair')

    def run(task):
        fixture, bits, arch, opt = task
        name = '%s-%d-%s-%s' % (fixture.stem, bits, arch, opt)
        d = work / name
        d.mkdir()
        abi = '-mlong-long-%dbit' % bits
        flags = ['-I' + str(ROOT/'support/gcc'), '-I' + str(ROOT/'support/common'),
                 '-I' + str(ROOT/'support/include'), '-march=' + arch, abi,
                 '-' + opt, '-S', fixture.name]
        result = dict(name=name, fixture=fixture.name, bits=bits, arch=arch,
                      opt=opt, status='FAIL', checks=[], assembly={})
        with (d/'run.log').open('w') as log:
            try:
                for tag, prefix in (('before', old), ('after', new)):
                    stage = d/tag
                    stage.mkdir()
                    (stage/fixture.name).write_bytes(fixture.read_bytes())
                    asm = stage/'field-v140.s'
                    subprocess.run([prefix/'bin/pdp10-dec-none-gcc', *flags, '-o', asm],
                        cwd=stage, env=dict(os.environ, PDP10_PREFIX=str(prefix)),
                        stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
                    result['assembly'][tag] = sha(asm)
                result['identical'] = result['assembly']['before'] == result['assembly']['after']
                for emu in ('aap', 'simh'):
                    subprocess.run([new/'bin/p10run', '--machine', 'pdp6', '--emulator', emu,
                        '--gcc-extra', abi, '--gcc-extra', '-march='+arch,
                        '--mode', 'deposit', '--exec-mode', 'step', '--step-limit', '10000000',
                        '--timeout', '30', '--workdir', d/'after'/emu, '--name', 'field-v140',
                        '--expect', '__test_exit=0', '--expect', 'fail_id=0',
                        SUPPORT[0], d/'after'/'field-v140.s', *SUPPORT[1:]],
                        env=dict(os.environ,PDP10_PREFIX=str(new)), stdout=log,
                        stderr=subprocess.STDOUT, check=True, timeout=45)
                    result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                result['error']=str(exc)
        print(name, result['status'], result.get('error',''), flush=True)
        return result

    tasks = list(itertools.product(FIXTURES, (71,72), ('base','pdp6'), ('O0','O2')))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, tasks))
    evidence = dict(schema='gcc-pdp6-field-offset-v140', old_cc1_sha256=sha(cc1(old)),
        cc1_sha256=sha(cc1(new)), test_sha256=sha(Path(__file__)),
        fixture_sha256={f.name:sha(f) for f in FIXTURES},
        support_sha256={f.name:sha(f) for f in SUPPORT}, results=results)
    with (work/'results-v140.json').open('x',encoding='ascii') as f:
        json.dump(evidence,f,indent=2,sort_keys=True)
        f.write('\n')
    print('%d/%d cells; %d guest checks; %d assembly identical' % (
        sum(r['status']=='PASS' for r in results),len(results),
        sum(len(r['checks']) for r in results),sum(r.get('identical',False) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
