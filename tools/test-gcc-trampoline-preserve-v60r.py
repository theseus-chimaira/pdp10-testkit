#!/usr/bin/env python3
"""Check the local closure callback ABI with an independent assembly caller."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / 'tests/semantic/regression'
SUPPORT = ROOT / 'support'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path,
                        default=Path(os.environ['PDP10_PREFIX']))
    args = parser.parse_args()
    prefix = args.prefix.resolve()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-trampoline-preserve-v60r-', dir=tmp))
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               PATH=str(prefix / 'bin') + os.pathsep + os.environ['PATH'])
    print('Evidence:', work, flush=True)

    def run(case):
        cpu, opt = case
        path = work / (cpu + '-' + opt)
        path.mkdir()
        asm = path / 'test.s'
        log = path / 'test.log'
        with log.open('w') as out:
            subprocess.run([prefix / 'bin/pdp10-dec-none-gcc',
                            '-march=' + cpu, '-munextended', '-' + opt,
                            '-S', TEST / 'gcc-trampoline-preserve-v60r.c',
                            '-o', asm], env=env, stdout=out,
                           stderr=subprocess.STDOUT, timeout=60, check=True)
            result = subprocess.run([prefix / 'bin/p10run', '--machine', cpu,
                                     '--mode', 'deposit', '--exec-mode', 'step',
                                     '--step-limit', '1000000', '--timeout', '18',
                                     '--workdir', path / 'run', '--name', 'tramp-v60r',
                                     '--expect', '__test_exit=0', '--expect', 'fail_id=0',
                                     SUPPORT / 'crt0-upstream-v1.s', asm,
                                     TEST / 'gcc-trampoline-preserve-caller-v60r.s',
                                     SUPPORT / 'exit-v1.s', SUPPORT / 'abort-v1.s'],
                                    env=env, stdout=out, stderr=subprocess.STDOUT,
                                    timeout=40)
        print(cpu, opt, 'PASS' if result.returncode == 0 else 'FAIL', log,
              flush=True)
        return result.returncode == 0

    cases = [(cpu, opt) for cpu in ('pdp6', 'ka10', 'ki10', 'ks10')
             for opt in ('O0', 'O1', 'O2', 'Os')]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, cases))
    print('%d/%d PASS' % (sum(results), len(results)), flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
