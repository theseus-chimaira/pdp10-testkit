#!/usr/bin/env python3
"""Verify real GCC multilib selection and ABI-neutral libc extraction.

No archive substitution, private driver wrapper or helper stubs are used.
Native and raw archive members are compared using the DARC1 reader and
all guest links are independently replayed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-archive-v31.py'))
audit = ref['audit']
verify_link = ref['verify_link']
RAW = '-mlong-long-72bit'
NATIVE = '-mlong-long-71bit'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--kind', choices=('all','selection','libc'), default='all')
    args = parser.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    gcc = prefix/'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-multilib-v39.', dir=tmp))
    active = prepare_script_prefix(work, prefix, 'gcc')
    env = dict(os.environ, PDP10_PREFIX=str(active), P10PERF_AAP_V2='1')
    print('Evidence:', work, flush=True)

    def query(*flags):
        return subprocess.check_output([gcc, *flags], env=env, text=True).strip()

    assert set(query('-print-multi-lib').splitlines()) == {'.;', 'raw72;@mlong-long-72bit', 'pdp6;@march=166', 'pdp6/raw72;@march=166@mlong-long-72bit'}
    paths = {bits: Path(query(flag, '-print-libgcc-file-name')).resolve()
             for bits, flag in ((71, NATIVE), (72, RAW))}
    assert paths[72] == paths[71].parent/'raw72/libgcc.a'
    variants = ((71, ()), (71, (NATIVE,)), (72, (RAW,)),
                (72, (NATIVE, RAW)), (72, (RAW, NATIVE)))
    for bits, flags in variants:
        assert query(*flags, '-print-multi-directory') == ('.' if bits == 71 else 'raw72')
        assert Path(query(*flags, '-print-libgcc-file-name')).resolve() == paths[bits]
    libs = {71: (active/'lib/libc.a').resolve(),
            72: paths[72].parent/'freestanding/libp10c-v2.a'}
    # p10run defaults to the explicit PDP-6 architecture for these
    # guests. Preserve the portable paths for default-driver checks.
    paths = {bits: Path(query('-march=pdp6', flag, '-print-libgcc-file-name')).resolve()
             for bits, flag in ((71, NATIVE), (72, RAW))}
    assert paths[72] == paths[71].parent/'raw72/libgcc.a'
    archives = {bits: {'libgcc':audit.archive(paths[bits]), 'libc':audit.archive(libs[bits])}
                for bits in (71, 72)}
    for bits in (71, 72):
        for name, a in archives[bits].items():
            print(bits, name, len(a['members']), a['sha256'], flush=True)
            assert all(not m['entry'] for m in a['members'].values())
            assert all(s in a['index'] for m in a['members'].values()
                       for s,k,*_ in m['symbols'] if k==2)
    assert archives[71]['libgcc']['index'].keys() == archives[72]['libgcc']['index'].keys()
    native,raw = (archives[bits]['libc'] for bits in (71, 72))
    assert set(native['index']) - set(raw['index']) == {'__kcc_fixdfdi','__kcc_floatdidf'}
    assert set(raw['index']) <= set(native['index'])
    for sym,off in raw['index'].items():
        assert raw['members'][off] == native['members'][native['index'][sym]]
    print('PASS driver selection, symbol closure, neutral libc identity', flush=True)

    def run(task):
        src,bits,opt,flags,tag,wide = task
        path = work/tag
        path.mkdir()
        rd = path/'run'
        extra = [item for flag in flags for item in ('--gcc-extra',flag)]
        # Compile C inside p10run, so the very same option selects code
        # generation and the archive (unlike precompiled assembly tests).
        with (path/'run.log').open('w') as log:
            proc = subprocess.run([prefix/'bin/p10run','--machine','pdp6',
                '--emulator','aap','--mode','deposit','--exec-mode','step',
                '--step-limit','10000000','--timeout','120','--workdir',rd,
                '--name','archive-v31',*extra,'--gcc-extra','-'+opt,
                '--gcc-extra','-std=gnu99','--expect','__test_exit=0',
                ROOT/'support/crt0-upstream-v1.s',ROOT/src],env=env,
                stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True)
            return False, set()
        fields = dict(line.split('=',1) for line in (rd/'archive-v31.report.txt').read_text().splitlines()
                      if '=' in line and line.split('=',1)[0] in ('libc','libgcc','integer_abi','entry'))
        assert fields['integer_abi']==str(bits) and fields['entry']=='1000'
        assert Path(fields['libgcc']).resolve()==paths[bits]
        assert Path(fields['libc']).resolve()==libs[bits]
        extracted = verify_link(rd,archives[bits],False)
        if wide:
            assert ('libgcc',archives[bits]['libgcc']['index']['__udivdi3']) in extracted
        return True,{off for name,off in extracted if name=='libc'}

    if args.kind != 'libc':
        # The quotient crosses the low-word sign-copy seam.  A wrong
        # compiler ABI or wrong archive produces different physical words.
        q = (1<<40) + (1<<35) + 7
        a = 3*q+2
        for i,(bits,flags) in enumerate(variants):
            hi,lo = divmod(q,1<<(bits-36))
            if bits == 71:
                lo |= hi & (1<<35)
            src = work/('abi-probe-%d-v39.c'%i)
            src.write_text(r'''#include <string.h>
typedef unsigned long W;
typedef unsigned long long U;
static volatile U a = %dULL, b = 3ULL;
static union { U u; W w[2]; } result;
static W copy[2];
int main(void)
{
    result.u = a / b;
    memcpy(copy, result.w, sizeof copy);
    return copy[0] != 0%012oUL || copy[1] != 0%012oUL;
}
'''%(a,hi,lo),encoding='ascii')
            ok,_ = run((src,bits,'O2',flags,src.stem,True))
            if not ok:
                return 1
        print('5/5 compiled ABI selection probes PASS',flush=True)
    if args.kind != 'selection':
        for bits in (71, 72):
            flag = RAW if bits==72 else NATIVE
            tasks = [(src,bits,opt,(flag,),Path(src).stem+'-'+str(bits)+'-'+opt,False)
                     for src in ref['LIBC'] for opt in ('O0','O2','Os')]
            with ThreadPoolExecutor(max_workers=args.jobs) as ex:
                result=list(ex.map(run,tasks))
            count=sum(ok for ok,_ in result)
            selected=set().union(*(s for _,s in result))
            print('%d-bit libc: %d/%d PASS; %d/%d members extracted' %
                  (bits,count,len(result),len(selected),len(archives[bits]['libc']['members'])),flush=True)
            if not all(ok for ok,_ in result):
                return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
