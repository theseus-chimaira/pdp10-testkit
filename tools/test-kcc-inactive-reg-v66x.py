#!/usr/bin/env python3
"""Test the actual producer with reused secondary-register fields."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / 'misc/kcc-regression'
SOURCES = ('ccasmb cccreg cccse cccode ccdata ccdbug ccerr cceval ccgen ccgen1 '
           'ccgen2 ccgswi ccjskp ccnode ccreg ccsym cctype ccopt ccoututil '
           'cckpwrite cckpout cckirread ccvla cckpread').split()


def run_fixture(fixture, description):
    """Compile an actual producer fixture for both supported ring sizes."""
    source = Path(os.environ.get('KCC_SOURCE', Path.home() / 'git/kcc')).resolve()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=Path(fixture).stem+'.', dir=tmp) as path:
        work = Path(path)
        for ring in (64,16):
            flags = [os.environ.get('HOSTCC','cc'), '-std=c99', '-O0', '-funsigned-char',
                     '-DHOST_DAIMOS=1', '-DHOST_UNIX=0', '-DKCC_PHASE_GEN=1',
                     '-DMAXCODE='+str(ring), '-I'+str(source)]
            driver = work/'driver.o'
            subprocess.run(flags + ['-O2', '-Dmain=kcc_unused_main', '-c', str(source/'cc.c'),
                                    '-o', str(driver)], check=True)
            exe = work/'producer-test'
            subprocess.run(flags + [str(FIX/fixture), str(driver),
                            *[str(source/(s+'.c')) for s in SOURCES],
                            str(FIX/'host-daimos-path-v1.c'), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], cwd=work, check=True, timeout=30)
            print('PASS ring',ring,description,flush=True)


def main():
    run_fixture('kcc-pcode-inactive-reg-v66x.c',
                '64 inactive-field controls and preserved-operand check')


if __name__ == '__main__':
    main()
