#!/usr/bin/env python3
"""Compile real C callers against the shared native/raw library variants."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'misc/compat/pdp6-libc-memory-v58.c'


def main():
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='pdp6-libc-memory-v58.',dir=tmp))
    print('Evidence:',work,flush=True)
    active = {cc:prepare_script_prefix(work/cc,prefix,cc) for cc in ('gcc','kcc')}
    profiles = [('gcc',opt,bits) for opt in ('O2','Os') for bits in (71,72)]
    profiles += [('kcc',opt,71) for opt in ('opt','noopt')]
    def run(profile):
        cc,opt,bits = profile
        folder = work/('%s-%s-%d'%(cc,opt,bits))
        folder.mkdir()
        asm = folder/'caller-v58.s'
        if cc == 'gcc':
            flags = [prefix/'bin/pdp10-dec-none-gcc','-S','-'+opt,'-std=c99',
                     '-fno-builtin','-march=166','-mlong-long-%dbit'%bits]
        else:
            flags = [prefix/'bin/kcc','-S','-v=nostats','-x=pdp6','-m=gas',
                     '-I'+str(prefix/'lib/kcc/include')]
            if opt=='noopt':flags.append('-n')
        subprocess.run([*flags,'-o',asm,SOURCE],check=True,timeout=60)
        images = []
        for backend in ('aap','simh'):
            path = folder/backend
            env = dict(os.environ,PDP10_PREFIX=str(active[cc]),P10PERF_AAP_V2='1')
            cmd = [prefix/'bin/p10run','--machine','pdp6','--emulator',backend,
                   '--mode','deposit','--exec-mode','step','--step-limit','10000000',
                   '--timeout','120','--workdir',path,'--name','guest',
                   '--gcc-extra','-mlong-long-%dbit'%bits,
                   '--expect','__test_exit=0','--expect','fail_id=0',
                   ROOT/'support/crt0-upstream-v1.s',asm]
            p = subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=140)
            (folder/(backend+'.log')).write_text(p.stdout+p.stderr)
            assert p.returncode==0,(folder,backend,p.stdout[-1000:],p.stderr[-1000:])
            report = (path/'guest.report.txt').read_text()
            assert 'result=PASS\n' in report
            fields = dict(line.split('=',1) for line in report.splitlines()
                          if '=' in line and line.split('=',1)[0] in ('libc','integer_abi'))
            expected = (prefix/'lib/gcc-lib/pdp10-dec-none/3.2/raw72/freestanding/libp10c-v2.a'
                        if bits==72 else prefix/'lib/kcc/freestanding/libp10c-v2.a'
                        if cc=='kcc' else prefix/'lib/gcc-lib/pdp10-dec-none/3.2/freestanding/libp10c-v2.a')
            assert Path(fields['libc']).samefile(expected),(folder,fields,expected)
            assert fields['integer_abi']==str(bits),(folder,fields)
            images.append((path/'guest.dxr').read_bytes())
        assert images[0]==images[1],folder
        print(cc,opt,bits,'AAP/SIMH PASS',flush=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        list(ex.map(run,profiles))
    print('12/12 compiled C memory configurations PASS')


if __name__=='__main__':
    main()
