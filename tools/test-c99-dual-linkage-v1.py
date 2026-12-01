#!/usr/bin/env python3
"""Independent ISO C99 inline linkage and address tests for both compilers.

Use the canonical compiler profiles, real assembler/linker and simulator.
Keep failures and commands in versioned scratch directories, and run every
profile even if a compiler fails. No weak definitions or synthetic providers.
"""
import argparse
import concurrent.futures
import csv
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ['PDP10_PREFIX'])
SUPPORT = ROOT / 'support'
HEADER = '''inline int shared(int x) { return x+3; }
inline int unreferenced(int x) { return x+4; }
'''
SOURCES = {
    'caller': '''#include "inline.h"
extern int (*address(void))(int);
extern int invoke(int);
int (*volatile fp)(int)=shared;
int main(void) {
    if (shared(4)!=7 || fp(5)!=8 || invoke(6)!=9) return 1;
    if (fp!=shared || address()!=shared) return 2;
    return 0;
}
''',
    'other': '''#include "inline.h"
int (*address(void))(int) { return shared; }
int invoke(int n) { return shared(n); }
''',
    'provider': '''#include "inline.h"
extern inline int shared(int);
''',
    'duplicate': 'extern inline int shared(int x) { return x+3; }\n',
}


def run(cmd, work, log):
    args = [str(x) for x in cmd]
    with log.open('a') as out:
        out.write('$ ' + ' '.join(args) + '\n')
        out.flush()
        try:
            r = subprocess.run(args, cwd=work, stdout=out,
                               stderr=subprocess.STDOUT, timeout=60)
            return r.returncode
        except subprocess.TimeoutExpired:
            return 124
        except OSError as error:
            out.write(str(error)+'\n')
            return 127


def cell(base, compiler, machine, arch, opt):
    work = base/(compiler+'-'+machine+'-'+arch+'-'+opt.lstrip('-'))
    work.mkdir()
    log = work/'cell.log'
    (work/'inline.h').write_text(HEADER, encoding='ascii')
    for name, source in SOURCES.items():
        (work/(name+'.c')).write_text(source, encoding='ascii')
        if compiler == 'kcc':
            flags = [PREFIX/'bin/kcc', '-Pc99', opt, '-x='+arch, '-m=gas', '-I./', '-S']
        else:
            flags = [PREFIX/'bin/pdp10-dec-none-gcc', '-std=iso9899:1999', '-pedantic-errors',
                     '-ffreestanding', opt, '-march='+arch, '-S']
        rc = run(flags+[name+'.c','-o',name+'.s'], work, log)
        if rc:
            message=log.read_text(errors='replace').lower()
            status=('timeout' if rc==124 else 'setup_fail' if rc in (125,126,127)
                    else 'compiler_ice' if rc<0 or rc>=128 or 'internal error' in message
                    or 'internal compiler error' in message else 'compile_fail')
            return compiler,machine,arch,opt,status,str(log)
    def link(names, tag):
        cmd = [PREFIX/'bin/p10run','--machine',machine,'--mode','deposit',
               '--exec-mode','step','--step-limit','100000000','--timeout','18',
               '--workdir',work/tag,'--name',tag,'--expect','__test_exit=0',
               SUPPORT/'crt0-upstream-v1.s',*[work/(n+'.s') for n in names],
               SUPPORT/'exit-v1.s',SUPPORT/'abort-v1.s']
        path = work/(tag+'.log')
        rc = run(cmd,work,path)
        return rc,path.read_text(errors='replace')
    rc, result = link(['caller','other','provider'],'valid')
    if rc:
        return compiler,machine,arch,opt,'link_fail' if 'link failed' in result else 'run_fail',str(log)
    # The missing-provider case takes its address, so optional call inlining
    # cannot eliminate the required external definition.
    for names, tag in [(['caller','other'],'missing'),
                       (['caller','other','provider','duplicate'],'duplicate')]:
        rc,result = link(names,tag)
        expected=('undefined symbol: shared' if tag=='missing' else 'duplicate global: shared')
        if not (0 < rc < 124 and 'link failed' in result and expected in result):
            return compiler,machine,arch,opt,tag+'_not_rejected',str(log)
    return compiler,machine,arch,opt,'pass',str(log)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--compiler',choices=('all','kcc','gcc'),default='all')
    p.add_argument('--out-dir',type=Path)
    args=p.parse_args()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    base=args.out_dir or Path(tempfile.mkdtemp(prefix='c99-dual-linkage-v1.',dir=tmp))
    base.mkdir(parents=True,exist_ok=True)
    machines=('pdp6','ka10','ki10','ks10')
    profiles=[(m,m) for m in machines]+[(m,'base') for m in machines]+[(m,'pdp10') for m in machines[1:]]
    compilers=('kcc','gcc') if args.compiler=='all' else (args.compiler,)
    jobs=[(base,c,m,a,o) for c in compilers for m,a in profiles
          for o in (('-n','-O') if c=='kcc' else ('-O0','-O1','-O2','-Os'))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool, (base/'results.tsv').open('w') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(('compiler','machine','arch','opt','status','log'))
        failed=0
        for row in pool.map(lambda x:cell(*x),jobs):
            writer.writerow(row);f.flush();print(*row[:5],flush=True)
            failed+=row[4]!='pass'
    print('%d/%d multi-unit profiles passed; evidence: %s'%(len(jobs)-failed,len(jobs),base))
    return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(main())
