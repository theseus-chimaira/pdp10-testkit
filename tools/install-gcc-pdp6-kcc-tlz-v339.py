#!/usr/bin/env python3
"""Install the already source-corrected host KCC TLZ operand emitter.

The independent KCC compiler remains independent of GCC. Only its host
executable is replaced. Preserve every installed library and other tool.
Use the exact pre-correction build, existing TLZ regression and installed
GCC/KCC smoke tests; roll back the executable if any check fails.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
B = runpy.run_path(str(ROOT / 'tools/install-gcc-pdp6-host-link-v338.py'))
sha, require, replace = B['sha'], B['require'], B['replace']
OLD = 'f0e9f205a6718cb41b9765d9d7f73bc3130d3d2407156078fffd7f785539c459'
NEW = '05451a81eba0cb4ad11130a63604956be4339d436ef8a9034f27babf67ba03a4'
SOURCE = '3f7bc1fbeb67a3bf1f826ec1f3380265f2ab20c7'
WORK = Path.home() / 'tmp/gcc-phase-g-tools-v339.W9BhqMhK'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        p.add_argument('--' + key, type=Path, required=True)
    a = p.parse_args(); prefix, w = a.prefix.resolve(), a.work.resolve(); w.mkdir(); bin = prefix / 'bin'
    manifest = M / 'PDP6-GCC-PHASE-G-HOST-LINK-20261208-V338.json'
    require(sha(manifest) == 'dc50a1f3894578bd0e2ead0a2f202033f033afa1316b64b972930498b784a654', 'v338 manifest')
    prior = json.loads(manifest.read_text()); before = dict(prior['tool_sha256'])
    halfword = WORK / 'halfword-r3.json'
    require(sha(halfword) == '1df8919c3f70742d02ad9075dbb58db8b46e5cf2f4e8f7b4bf88187baef87cec', 'v339 request report')
    proof = json.loads(halfword.read_text()); require(proof['marked_intervals'] == 688 and proof['retained_model_runs'] == 464, 'halfword proof extent')
    before['dlink'] = proof['tool_sha256']['dlink']
    require(before == proof['tool_sha256'] and before['kcc'] == OLD, 'tool predecessor')
    candidate = WORK / 'kcc-build-v339/kcc'; oldbuild = WORK / 'kcc-before-build-v339/kcc'
    require(sha(candidate) == NEW and sha(oldbuild) == OLD, 'source builds')
    repo = ROOT.parent / 'kcc'
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args], text=True).strip()
    require(git('rev-parse', 'HEAD') == SOURCE and not git('status', '--porcelain'), 'KCC source drift')
    require(set(git('diff', '--name-only', 'e10e46f..HEAD').splitlines()) == {'ccout.c', 'STATUS.MD', 'runtime/libc/p10stdio-format-v2.c'}, 'KCC change extent')
    for k, h in prior['installed_sha256'].items():
        require(sha(prefix / k) == h, 'installed drift ' + k)
    for k, h in before.items():
        require(sha(bin / k) == h, 'tool drift ' + k)
    require("AssertionError: ('m00', 70368744177662, 1)" in (WORK / 'tlz-old.log').read_text(), 'old negative')
    require('39 exact TLZ immediate checks PASS' in (WORK / 'tlz-new.log').read_text() and '234 actual PDP-6 mask checks PASS' in (WORK / 'tlz-new.log').read_text(), 'candidate proof')
    objects = {}
    for n in ('masks', 'main'):
        old, new = (WORK / 'tlz-objects' / (n+'-'+v+'.dobj') for v in ('old', 'new'))
        require(sha(old) == sha(new), 'TLZ object delta ' + n); objects[n] = sha(new)
    dest = bin / 'kcc'; require(dest.is_file() and not dest.is_symlink() and dest.stat().st_nlink == 1, 'unsafe KCC destination')
    mode = stat.S_IMODE(dest.stat().st_mode); backup = w / 'kcc-before-v339'; shutil.copy2(dest, backup); require(sha(backup) == OLD, 'backup identity')
    journal = dict(state='PREPARED', before=OLD, after=NEW, backup=str(backup))
    B['B']['atomic_json'](w / 'transaction.json', journal)
    env = dict(os.environ, PDP10_PREFIX=str(prefix), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for k in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'CPATH', 'C_INCLUDE_PATH', 'SIMH_PDP6', 'DAS_SCRATCH'):
        env.pop(k, None)
    def run(cmd, log, timeout=240, extra=None):
        with log.open('wb') as f:
            subprocess.run(cmd, env=dict(env, **(extra or {})), stdout=f, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    after = dict(before, kcc=NEW); done = False
    try:
        require(sha(dest) == OLD, 'concurrent KCC replacement')
        replace(candidate, dest, mode); done = True; require(sha(dest) == NEW, 'installed KCC')
        tlz = w / 'tlz-live'; run(['python3', ROOT / 'tools/test-kcc-left-mask-20261206-v1.py', tlz, dest], w / 'tlz-live.log')
        t = (w / 'tlz-live.log').read_text(); require('39 exact TLZ immediate checks PASS' in t and '234 actual PDP-6 mask checks PASS' in t, 'installed TLZ result')
        for n in ('masks', 'main'):
            require(sha(tlz / (n+'.s')) == sha(WORK / 'tlz-new' / (n+'.s')), 'installed assembly '+n)
        run([bin/'p10run', '--machine', 'pdp6', '--emulator', 'aap', '--mode', 'deposit', '--start', '1000', '--exec-mode', 'step', '--step-limit', '18000000', '--timeout', '120', '--workdir', w/'tlz-aap', '--name', 'mask', '--expect', '__test_exit=0', ROOT/'misc/kcc-regression/semantic-crt0.s', tlz/'masks.s', tlz/'main.s'], w/'tlz-aap.log')
        require('PASS mask on pdp6' in (w/'tlz-aap.log').read_text(), 'AAP mask result')
        require(sha(tlz/'run/mask.dxr') == sha(w/'tlz-aap/mask.dxr'), 'mask model image identity')
        run(['python3', ROOT/'tools/test-kcc-host-personality-v67e.py'], w/'personality.log', extra={'KCC_PROFILE_CC': str(dest)})
        run(['python3', ROOT/'tools/test-pdp6-libc-memory-v58.py'], w/'memory-smoke.log')
        smoke = (w/'memory-smoke.log').read_text(); require('12/12 compiled C memory configurations PASS' in smoke and 'FAIL' not in smoke, 'memory smoke')
        for k, h in after.items(): require(sha(bin/k) == h, 'post tool drift '+k)
        for k, h in prior['installed_sha256'].items(): require(sha(prefix/k) == h, 'post installed drift '+k)
        report = dict(schema='gcc-pdp6-kcc-tlz-install-v339', script_sha256=sha(__file__), source_commit=SOURCE, source_sha256=sha(repo/'ccout.c'), before_tool_sha256=before, tool_sha256=after, installed_sha256=prior['installed_sha256'], backup=str(backup), state='INSTALLED', rollback=False, tlz_immediate_checks=39, tlz_model_value_checks=468, tlz_model_runs=2, memory_model_runs=12, tlz_object_sha256=objects, tlz_image_sha256=sha(tlz/'run/mask.dxr'), halfword_report_sha256=sha(halfword), logs={f.name:sha(f) for f in w.glob('*.log')})
        with a.output.open('x') as out: json.dump(report, out, sort_keys=True, indent=2); out.write('\n')
        journal['state'] = 'INSTALLED'; B['B']['atomic_json'](w/'transaction.json', journal)
    except BaseException:
        if done:
            require(sha(dest) == NEW, 'concurrent KCC change during rollback'); replace(backup, dest, mode); require(sha(dest) == OLD, 'rollback failed')
        journal['state'] = 'ROLLED_BACK'; B['B']['atomic_json'](w/'transaction.json', journal); raise
    print('PASS KCC installed: 39 immediate checks, 468 model-value checks, 12 memory smoke runs', flush=True)


if __name__ == '__main__':
    main()
