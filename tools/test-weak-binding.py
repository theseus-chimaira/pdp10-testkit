#!/usr/bin/env python3
"""Independent weak-binding object fixtures, host and resident linkers."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DAIMOS = ROOT.parent / 'DAIMOS'
H = runpy.run_path(str(ROOT / 'tools/test-darc-framing-v162.py'))
obj, sym, rel, halves, sixbit, write, read, archive = (
    H[k] for k in ('object_words', 'symbol', 'record', 'halves', 'sixbit', 'write', 'read', 'make_archive'))
HALT = H['HALT']
PTR = 0o1100000000


def weak_object(version, text, data, symbols, relocs, entry=0):
    words = obj(version, text, data, 0, symbols, relocs, entry)
    words[0] = sixbit('DOBJ%dW' % version)
    return words


def fixtures():
    for name, binding, provider, needed, value in (
        ('missing', 4, None, False, 0),
        ('weak-defined', 3, None, False, 7),
        ('optional-no-extract', 4, 1, False, 0),
        ('strong-overrides', 3, 1, True, 11),
        ('first-weak-wins', 3, 3, True, 7),
        ('archive-weak-provider', 2, 3, False, 11),
    ):
        for base in (0, 0o20):
            symbols = [sym(1, 1, 'start', 0), sym(binding, 0, 'hook', 7 if binding == 3 else 0)]
            text = [HALT, 0, PTR]
            relocs = [rel(1, 1, 2, 0, 2, 0), rel(1, 2, 2, 4 if binding != 2 else 0, 2, 0)]
            values = [HALT, value, PTR | value if binding == 2 or value else 0]
            if needed:
                symbols.append(sym(2, 0, 'force', 0))
                text.append(0); relocs.append(rel(1, 3, 2, 0, 3, 0)); values.append(17)
            if binding == 2:
                root = obj(1, text, [], 0, symbols, relocs, 1)
            else:
                root = weak_object(1, text, [], symbols, relocs, 1)
            lib = []
            if provider:
                defs = [sym(provider, 0, 'hook', 11), sym(1, 0, 'force', 17)]
                member = (weak_object(1, [], [], defs, []) if provider == 3 else
                          obj(1, [], [], 0, defs, []))
                lib, _ = archive([(member, ['hook', 'force'])])
            expected = [sixbit('DXR2  ')&~0o777777, halves(len(text), 0),
                        halves(len(text), 0o2000), *values, 0]
            yield dict(name=name, base=base, relax=False, root=root, provider=lib,
                       has_provider=bool(lib), expected=expected, old_expected=[])


def compiler_checks(a, w, tools):
    """Compile the original alias test and test actual linked C semantics."""
    gcc = a.gcc or tools/'pdp10-dec-none-gcc'
    das = a.assembler or tools/'das'
    cc = [gcc] + (['-B'+str(gcc.parent)+'/'] if gcc.name == 'xgcc' else [])
    source = ROOT/'tests/codegen/upstream-gcc/compile/20011119-2.c'
    for arch in ('base','pdp6','pdp10','ka10'):
        for opt in ('0','1','2','s'):
            asm = w/('alias-'+arch+'-'+opt+'.s')
            subprocess.run([*cc,'-S','-O'+opt,'-march='+arch,source,'-o',asm],check=True)
            ob = asm.with_suffix('.dobj')
            subprocess.run([das,'-c','-o',ob,asm],check=True)
            dump = subprocess.check_output([a.host_dir/'pdp10-objdump','-t',ob],text=True)
            assert 'WDEF' in dump and 'foo' in dump, dump
    print('PASS 16 GCC alias assembly combinations',flush=True)
    if a.host_only: return
    src = w/'weak-c.c'; override = w/'weak-override.c'
    src.write_text("""extern int missing(void) __attribute__((weak));
extern char absent __attribute__((weak));
char *absent_pointer = &absent;
char slot __attribute__((weak)) = 7;
char *slot_pointer = &slot;
/* Forty 9-bit bytes = ten words.  This forces a multi-digit POINT
   address displacement, including when a strong definition overrides it. */
char weak_array[48] __attribute__((weak)) = { [40] = 7 };
char *volatile weak_offset = &weak_array[40];
static volatile unsigned offset_index = 40;
int implementation(void) { return 11; }
extern int hook(void) __attribute__((weak, alias("implementation")));
volatile int __test_exit;
int main(void)
{
    if (missing || &absent || absent_pointer) return 1;
    if (hook() != EXPECT_HOOK) return 2;
    if (slot != EXPECT_SLOT || *slot_pointer != EXPECT_SLOT) return 3;
    if (weak_offset != &weak_array[offset_index] ||
        *weak_offset != EXPECT_SLOT) return 4;
    return 0;
}
""",encoding='ascii')
    override.write_text('int hook(void) { return 19; }\nchar slot = 9;\n'
                        'char weak_array[48] = { [40] = 9 };\n',encoding='ascii')
    env = dict(os.environ,PDP10_PREFIX=str(a.prefix),PDP10_AS=str(das),PDP10_DLINK=str(a.host_dir/'dlink'),PATH=str(tools)+':'+os.environ['PATH'])
    for cpu in ('pdp6','ka10'):
        for opt in ('0','2','s'):
            for strong in (False,True):
                d = w/('c-'+cpu+'-'+opt+'-'+str(int(strong)));d.mkdir()
                asm = d/'weak.s'
                subprocess.run([*cc,'-S','-O'+opt,'-march='+cpu,'-DEXPECT_HOOK='+('19' if strong else '11'),'-DEXPECT_SLOT='+('9' if strong else '7'),src,'-o',asm],check=True)
                inputs = [asm]
                if strong:
                    other=d/'override.s'
                    subprocess.run([*cc,'-S','-O'+opt,'-march='+cpu,override,'-o',other],check=True)
                    inputs.append(other)
                with (d/'run.log').open('w') as log:
                    subprocess.run([tools/'p10run','--machine',cpu,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',d/'run','--name','weak-c','--expect','__test_exit=0',ROOT/'misc/kcc-regression/semantic-crt0.s',*inputs],stdout=log,stderr=subprocess.STDOUT,check=True,env=env,timeout=30)
    print('PASS 12 GCC runtime weak-binding cases',flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix', type=Path, default=Path(os.environ['PDP10_PREFIX']))
    ap.add_argument('--host-dir', type=Path, default=None)
    ap.add_argument('--work', type=Path)
    ap.add_argument('--host-only', action='store_true')
    ap.add_argument('--gcc', type=Path)
    ap.add_argument('--assembler', type=Path)
    a = ap.parse_args()
    tmp = Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp')); tmp.mkdir(exist_ok=True)
    w = a.work or Path(tempfile.mkdtemp(dir=tmp, prefix='weak-binding.'))
    w.mkdir(exist_ok=True)
    tools = a.prefix/'bin'
    a.host_dir = a.host_dir or tools
    cases = list(fixtures())
    for i, c in enumerate(cases):
        d = w / ('host-%02d' % i); d.mkdir()
        write(d/'root.dobj', c['root']); args = [d/'root.dobj']
        if c['has_provider']:
            write(d/'lib.darc', c['provider']); args.append(d/'lib.darc')
        out = d/'linked.dxr'
        subprocess.run([a.host_dir/'dlink', '-b', '%o'%c['base'], '-o', out, *args], check=True)
        assert read(out) == c['expected'], (c['name'], read(out), c['expected'])
    print('PASS %d host weak-binding cases' % len(cases), flush=True)
    compiler_checks(a, w, tools)
    if a.host_only:
        return
    source = DAIMOS/'userland/toolchain'
    include = [w, source, DAIMOS/'userland/libc', a.prefix/'include']
    include += [DAIMOS/'system/kernel'/x for x in ('boot','core','drivers','fs','mm','modules','proc','storage')]
    (w/'dlink-darc-index-fixture-v163.h').write_text(H['T']['native_header'](cases), encoding='ascii')
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix), PATH=str(tools)+':'+os.environ['PATH'])
    for cpu in ('pdp6', 'ka10'):
        for mode in ('opt','noopt'):
            d = w/(cpu+'-'+mode); d.mkdir()
            assemblies = []
            for src in (source/'dobj.c', DAIMOS/'userland/libc/stdlib.c', ROOT/'misc/tools/dlink-darc-index-native-v163.c'):
                asm = d/(src.stem+'.s')
                cmd = [tools/'kcc','-Pgnu99','-S','-v=nostats','-x='+cpu,'-m=gas']
                if mode == 'noopt': cmd.append('-n')
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run([*cmd,*['-I'+str(p) for p in include],'-o',asm,src], stdout=log, stderr=subprocess.STDOUT, check=True, env=env, timeout=60)
                assemblies.append(asm)
            with (d/'run.log').open('w') as log:
                subprocess.run([tools/'p10run','--machine',cpu,'--mode','deposit','--exec-mode','step','--step-limit','30000000','--timeout','90','--workdir',d/'run','--name','weak','--expect','__test_exit=0',ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,a.prefix/'lib/kcc/freestanding/kcc-libc-memcpy.s',a.prefix/'lib/kcc/freestanding/kcc-libc-memset.s'],stdout=log,stderr=subprocess.STDOUT,check=True,env=env,timeout=110)
            print('PASS resident %s %s: %d cases' % (cpu,mode,len(cases)*2),flush=True)
    print('Evidence:',w)


if __name__ == '__main__':
    main()
