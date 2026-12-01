#!/usr/bin/env python3
"""UCN linkage, sparse internal names, and phase transport from real source."""
import argparse
import concurrent.futures
import csv
import os
import subprocess
import tempfile
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ['PDP10_PREFIX'])
H = run_path(str(ROOT/'tools/test-kcc-inline-linkage-v66m.py'))
command, compile_source, link = (H[k] for k in ('command','compile_source','link'))
LOCAL = r'\u03b1'*62+r'\u03b2'
OTHER = r'\U000003B1'*62+r'\U000003B2'
LEFT = r'ext_\u03b1\u03b1\u03b2'
RIGHT = r'ext_\u03b1\u03b1\u03b3'
LEFT_ALT = r'ext_\U000003B1\U000003B1\U000003B2'
RIGHT_ALT = r'ext_\U000003B1\U000003B1\U000003B3'
SOURCES = {
    'left': f'''static int {LOCAL}(int x) {{ return x+1; }}
int {LEFT}(int x) {{ return {OTHER}(x); }}
int (*left_address(void))(int) {{ return {LOCAL}; }}
''',
    'right': f'''#define {LOCAL} 99
#undef {OTHER}
static int {OTHER}(int x) {{ return x+2; }}
int {RIGHT}(int x) {{ return {LOCAL}(x); }}
int (*right_address(void))(int) {{ return {OTHER}; }}
''',
    'caller': f'''extern int {LEFT_ALT}(int), {RIGHT_ALT}(int);
extern int (*left_address(void))(int), (*right_address(void))(int);
int (*volatile p)(int)={LEFT}, (*volatile q)(int)={RIGHT};
int main(void) {{
    if (p==q || p!={LEFT_ALT} || q!={RIGHT_ALT}) return 1;
    if (p(3)!=4 || q(3)!=5) return 2;
    if (left_address()==right_address()) return 3;
    if (left_address()(4)!=5 || right_address()(4)!=6) return 4;
    return 0;
}}
''',
}


def cell(base, compiler, machine, arch, opt, mode, phase_bin):
    work=base/(compiler+'-'+mode+'-'+machine+'-'+arch+'-'+opt[1:]);work.mkdir()
    status='pass'
    try:
        for name,src in SOURCES.items():
            (work/(name+'.c')).write_text(src,encoding='ascii')
            if compiler=='kcc':
                compile_source(work,name,arch,opt,mode,phase_bin)
            else:
                r=command([PREFIX/'bin/pdp10-dec-none-gcc','-std=iso9899:1999',
                           '-pedantic-errors','-ffreestanding',opt,'-march='+arch,
                           '-S',name+'.c','-o',name+'.s'],work,expected=False)
                (work/(name+'.log')).write_bytes(r.stderr)
                if r.returncode:
                    status='compiler_ice' if b'Internal compiler error' in r.stderr else 'compile_fail'
                    break
        if status=='pass':
            if compiler=='kcc':
                assert '$$Uext_$03b1$03b1$03b2' in (work/'left.s').read_text()
                assert '$$Uext_$03b1$03b1$03b3' in (work/'right.s').read_text()
                assert '$$J' not in (work/'left.s').read_text()
                assert '$$J' not in (work/'right.s').read_text()
            link(work,machine,['caller','left','right'],'valid')
    except (AssertionError,OSError,subprocess.TimeoutExpired) as exc:
        (work/'cell.log').write_text(repr(exc)+'\n',encoding='ascii',errors='backslashreplace')
        status='fail'
    return compiler,mode,machine,arch,opt,status


def phase_contract(base, phase):
    work=base/'protocol';work.mkdir()
    (work/'probe.c').write_text(SOURCES['left'],encoding='ascii')
    compile_source(work,'probe','pdp6','-n','full',phase)
    data=(work/'probe.kir').read_bytes();kp=(work/'probe.kp2').read_bytes()
    assert data[:9]==b'KIRM'+(14).to_bytes(5,'big')
    assert kp[:7]==b'KPCODED' and int.from_bytes(kp[7:12],'big') in (30,31,32,33)
    (work/'old.kir').write_bytes(b'KIRM'+(12).to_bytes(5,'big')+data[9:])
    r=command([phase/'kgen','-n','-x=pdp6','-m=gas','-S','old.kir','-o','old.kp2'],work,expected=False)
    assert r.returncode>0,r.stderr
    (work/'old.kp2').write_bytes(kp[:7]+(28).to_bytes(5,'big')+kp[12:])
    r=command([phase/'kopt','old.kp2','-o','old.s'],work,expected=False)
    assert r.returncode>0,r.stderr
    print('Two falsely downgraded UCN phase streams rejected',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',choices=('all','kcc','gcc'),default='all')
    p.add_argument('--phase-bin',type=Path)
    p.add_argument('--out-dir',type=Path)
    args=p.parse_args()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    base=args.out_dir or Path(tempfile.mkdtemp(prefix='c99-ucn-linkage-v1.',dir=tmp));base.mkdir(parents=True,exist_ok=True)
    machines=('pdp6','ka10','ki10','ks10')
    profiles=[(m,m) for m in machines]+[(m,'base') for m in machines]+[(m,'pdp10') for m in machines[1:]]
    compilers=('kcc','gcc') if args.compiler=='all' else (args.compiler,)
    phase=args.phase_bin.resolve() if args.phase_bin else None
    if phase:
        assert compilers==('kcc',)
        profiles=[(m,m) for m in machines]
        phase_contract(base,phase)
    jobs=[(base,c,m,a,o,mode,phase) for c in compilers for m,a in profiles
          for mode in (('integrated','core','full') if phase else ('cross',))
          for o in (('-n','-O') if c=='kcc' else ('-O0','-O1','-O2','-Os'))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool, (base/'results.tsv').open('w') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n');writer.writerow(('compiler','mode','machine','arch','opt','status'))
        passed=0
        for row in pool.map(lambda x:cell(*x),jobs):
            writer.writerow(row);f.flush();print(*row,flush=True);passed+=row[-1]=='pass'
    print('%d/%d UCN linkage profiles passed; evidence: %s'%(passed,len(jobs),base))
    return int(passed!=len(jobs))


if __name__=='__main__':
    raise SystemExit(main())
