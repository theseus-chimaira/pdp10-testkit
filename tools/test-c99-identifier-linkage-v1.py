#!/usr/bin/env python3
"""Check real cross-unit identity for long external and static identifiers.

The same static spelling in two objects must designate different functions;
external names differing only in character 63 must resolve independently.
The KCC phase test additionally checks private stream compatibility.
"""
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
LOCAL = 's' + 'a'*61 + 'x'
LEFT = 'e' + 'b'*61 + 'x'
RIGHT = 'e' + 'b'*61 + 'y'
SOURCES = {
    'left': f'''static int {LOCAL}(int x) {{ return x+1; }}
int {LEFT}(int x) {{ return {LOCAL}(x); }}
int (*left_address(void))(int) {{ return {LOCAL}; }}
''',
    'right': f'''static int {LOCAL}(int x) {{ return x+2; }}
int {RIGHT}(int x) {{ return {LOCAL}(x); }}
int (*right_address(void))(int) {{ return {LOCAL}; }}
''',
    'caller': f'''extern int {LEFT}(int), {RIGHT}(int);
extern int (*left_address(void))(int), (*right_address(void))(int);
int (*volatile p)(int)={LEFT}, (*volatile q)(int)={RIGHT};
int main(void) {{
    if (p==q || p!= {LEFT} || q!= {RIGHT}) return 1;
    if (p(3)!=4 || q(3)!=5) return 2;
    if (left_address()==right_address()) return 3;
    if (left_address()(4)!=5 || right_address()(4)!=6) return 4;
    return 0;
}}
''',
}


def cell(base, compiler, machine, arch, opt, mode, phase_bin):
    work=base/(compiler+'-'+mode+'-'+machine+'-'+arch+'-'+opt[1:])
    work.mkdir()
    log=work/'cell.log'
    try:
        for name,src in SOURCES.items():
            (work/(name+'.c')).write_text(src,encoding='ascii')
            if compiler=='kcc':
                compile_source(work,name,arch,opt,mode,phase_bin)
            else:
                command([PREFIX/'bin/pdp10-dec-none-gcc','-std=iso9899:1999',
                         '-pedantic-errors','-ffreestanding',opt,'-march='+arch,
                         '-S',name+'.c','-o',name+'.s'],work)
        link(work,machine,['caller','left','right'],'valid')
        log.write_text('PASS: real link and execution\n',encoding='ascii')
        return compiler,mode,machine,arch,opt,'pass'
    except (AssertionError,OSError,subprocess.TimeoutExpired) as exc:
        log.write_text(repr(exc)+'\n',encoding='ascii',errors='backslashreplace')
        return compiler,mode,machine,arch,opt,'fail'


def protocol(base, phase_bin):
    """Use actual generated streams, not hand-built substitutes."""
    work=base/'protocol';work.mkdir()
    (work/'short.c').write_text('int main(void){return 0;}\n',encoding='ascii')
    for dialect,magic,version in (('-Pc99',b'KIRX',10),('-Pansi',b'KIR9',9)):
        # Short records are byte-compatible with the historical protocol.
        compile_source(work,'short','pdp6','-n','full',phase_bin,dialect=dialect)
        data=(work/'short.kir').read_bytes()
        asm=(work/'short.s').read_bytes()
        (work/'old.kir').write_bytes(magic+version.to_bytes(5,'big')+data[9:])
        command([phase_bin/'kgen','-n','-x=pdp6','-m=gas','-S','old.kir','-o','old.kp2'],work)
        command([phase_bin/'kopt','old.kp2','-o','old.s'],work)
        assert (work/'old.s').read_bytes()==asm
        kp=(work/'old.kp2').read_bytes()
        assert kp[:7]==b'KPCODED' and int.from_bytes(kp[7:12],'big') in (30,31,32,33)
        for version in (27,30,31):
            (work/'legacy.kp2').write_bytes(kp[:7]+version.to_bytes(5,'big')+kp[12:])
            command([phase_bin/'kopt','legacy.kp2','-o','legacy.s'],work)
            assert (work/'legacy.s').read_bytes()==asm
    (work/'long.c').write_text(SOURCES['left'],encoding='ascii')
    compile_source(work,'long','pdp6','-n','full',phase_bin)
    data=(work/'long.kir').read_bytes()
    (work/'bad.kir').write_bytes(b'KIRX'+(10).to_bytes(5,'big')+data[9:])
    r=command([phase_bin/'kgen','-n','-x=pdp6','-m=gas','-S','bad.kir','-o','bad.kp2'],work,expected=False)
    assert r.returncode>0,r.stderr
    kp=(work/'long.kp2').read_bytes()
    (work/'bad.kp2').write_bytes(kp[:7]+(27).to_bytes(5,'big')+kp[12:])
    r=command([phase_bin/'kopt','bad.kp2','-o','bad.s'],work,expected=False)
    assert r.returncode>0,r.stderr
    # Corrupt the terminator of one actual 64-character graph name.
    # KIR symbol records have 7 leading fields and 15 trailing fields.
    malformed=bytearray(data);pos=9;found=False
    while pos+10<=len(malformed):
        kind=int.from_bytes(malformed[pos:pos+5],'big')
        count=int.from_bytes(malformed[pos+5:pos+10],'big')
        pos+=10
        if kind==3 and count==86:
            end=pos+(7+63)*5
            assert malformed[end:end+5]==bytes(5)
            malformed[end:end+5]=(ord('z')).to_bytes(5,'big')
            found=True;break
        pos+=5*count
    assert found
    (work/'unterminated.kir').write_bytes(malformed)
    r=command([phase_bin/'kgen','-n','-x=pdp6','-m=gas','-S','unterminated.kir','-o','bad.kp2'],work,expected=False)
    assert r.returncode>0,r.stderr
    print('KIR9/KIRX and KPCODED27/30/31 short compatibility; three malformed/legacy-long streams rejected',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',choices=('all','kcc','gcc'),default='all')
    p.add_argument('--phase-bin',type=Path)
    p.add_argument('--out-dir',type=Path)
    args=p.parse_args()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    base=args.out_dir or Path(tempfile.mkdtemp(prefix='c99-identifiers-v1.',dir=tmp));base.mkdir(parents=True,exist_ok=True)
    machines=('pdp6','ka10','ki10','ks10')
    profiles=[(m,m) for m in machines]+[(m,'base') for m in machines]+[(m,'pdp10') for m in machines[1:]]
    compilers=('kcc','gcc') if args.compiler=='all' else (args.compiler,)
    modes=('cross',)
    if args.phase_bin:
        compilers=('kcc',);profiles=[(m,m) for m in machines];modes=('integrated','core','full')
        protocol(base,args.phase_bin)
    if 'kcc' in compilers:
        work=base/'limit';work.mkdir()
        longname='a'*63+'x'
        (work/'overlong.c').write_text('static int '+longname+'=1;\nint main(void){return '+longname+'!=1;}\n',encoding='ascii')
        if args.phase_bin:
            binaries=[args.phase_bin/'kcc-integrated',args.phase_bin/'kcpp']
        else:
            binaries=[PREFIX/'bin/kcc']
        for binary in binaries:
            flags=['-Pc99','-n','-x=pdp6','-m=gas']
            if binary.name!='kcpp':flags.append('-S')
            r=command([binary,*flags,'overlong.c'],work,expected=False)
            assert r.returncode>0 and b'Identifier exceeds 63 characters' in r.stderr,r.stderr
        print('KCC explicit overlength identifier diagnostic PASS',flush=True)
    jobs=[(base,c,m,a,o,mode,args.phase_bin) for c in compilers for m,a in profiles
          for mode in modes for o in (('-n','-O') if c=='kcc' else ('-O0','-O1','-O2','-Os'))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool, (base/'results.tsv').open('w') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n');writer.writerow(('compiler','mode','machine','arch','opt','status'))
        passed=0
        for row in pool.map(lambda x:cell(*x),jobs):
            writer.writerow(row);f.flush();print(*row,flush=True);passed+=row[-1]=='pass'
    print('%d/%d identifier linkage profiles passed; evidence: %s'%(passed,len(jobs),base))
    return int(passed!=len(jobs))


if __name__=='__main__':
    raise SystemExit(main())
