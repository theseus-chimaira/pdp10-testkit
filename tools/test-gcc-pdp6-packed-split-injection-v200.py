#!/usr/bin/env python3
"""Inject real packed FIELD_DECL metadata into actual movsi expansion.

This is a synthetic producer test, not a natural C failure.  The C
probe has exactly one ordinary store; GDB attaches the real packed
field metadata and word-address shape that the late emitter formerly
accepted. The resulting program is compiled, independently linked and
run on both PDP-6 models. The old compiler is injected at final output.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'manifests/PDP6-GCC-PACKED-DI-FINAL-20261206-V199B.json'
V = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C, O, sha, require, L, guest = (V[k] for k in ('C', 'O', 'sha', 'require', 'L', 'guest'))
# Zero and displaced pointers, including 18-bit wraparound, and
# all three nonzero physical byte origins. Direct controls need no pointer.
CASES = [(p, off, 'nested') for p in (9, 18, 27)
         for off in (0, -1, 1, -262143, 262143, -131072, 131072)]
CASES += [(p, 0, 'direct') for p in (9, 18, 27)]
OLD_CASE = (18, 0, 'nested')


def probe_source(cases):
    lines = []
    for i, (pos, _, _) in enumerate(cases):
        lines += [
            ('struct layout_%d { unsigned before:%d; unsigned long word'
             ' __attribute__((packed)); unsigned after:9; }'
             ' __attribute__((packed));' % (i, pos)),
            'struct layout_%d layout_%d;' % (i, i),
            'void probe_%d(volatile unsigned long *p, unsigned long v)' % i,
            '{ *p = v; }']
    return '\n'.join(lines) + '\n'


def script(cases, bits, arch, opt, old):
    if old:
        stop = 'pdp10_output_movsi if which_alternative == 10 && insn->fld[3].rtx->fld[0].rtx->volatil'
        dest = 'insn->fld[3].rtx->fld[0].rtx'
    else:
        stop = 'pdp10_expand_packed_word_store if dest->code == MEM && dest->volatil'
        dest = 'dest'
    return '''set pagination off
set confirm off
python
import gdb
cases = %r
seen = set()
def inject():
    name = gdb.parse_and_eval('current_function_decl->decl.name->identifier.id.str').string()
    if not name.startswith('probe_'):
        return
    i = int(name[6:])
    if i in seen:
        raise RuntimeError('second store in ' + name)
    seen.add(i)
    pos, off, kind = cases[i]
    gdb.execute('set $d=%s')
    gdb.execute('set $decl=lookup_name(get_identifier("layout_%%d"))' %% i)
    gdb.execute('set $field=$decl->common.type->type.values->common.chain')
    gdb.execute('set $ref=build(COMPONENT_REF,$field->common.type,$decl,$field)')
    gdb.execute('set $addr=$d->fld[0].rtx')
    if kind == 'nested':
        gdb.execute('set $addr=gen_rtx_MEM(SImode,$addr)')
        gdb.execute('set $addr->volatil=1')
        if off:
            gdb.execute('set $addr=plus_constant_wide($addr,%%d)' %% off)
    gdb.execute('set $mem=gen_rtx_MEM(SImode,$addr)')
    gdb.execute('set $mem->volatil=1')
    gdb.execute('call set_mem_expr($mem,$ref)')
    if not %r:
        observed = int(gdb.parse_and_eval('pdp10_packed_word_store_position($mem)'))
        if observed != pos:
            raise RuntimeError('packed position mismatch')
    gdb.execute('set variable %s=$mem')
    print('INJECT', i, pos, off, kind)
end
break %s
commands
silent
python inject()
continue
end
run -quiet -march=%s -mlong-long-%dbit -%s -fno-builtin -fno-common -ffreestanding -da probe.c -o probe.s
python
print('INJECT_DONE', len(seen))
end
''' % (cases, dest, old, dest, stop, arch, bits, opt)


def oracle(cases):
    lines = [
        'volatile unsigned fail_id;',
        'static volatile unsigned long words[4];',
        'static volatile unsigned long pointer_word;',
        'static volatile unsigned long inputs[]={0,1,0777777777777UL,',
        '    0123456701234UL,0765432107654UL,0400000000000UL};',
    ]
    for i in range(len(cases)):
        lines.append('extern void probe_%d(volatile unsigned long *,unsigned long);' % i)
    lines += [
        'int main(void)', '{',
        '    unsigned i,k,p;', '    unsigned long v,mask,first,second,ptr;',
        '    for(i=0;i<%d;++i)for(k=0;k<sizeof(inputs)/sizeof(inputs[0]);++k) {' % len(cases),
        '        fail_id=i+1;',
        '        v=inputs[k];',
        '        words[0]=0111111111111UL;words[1]=0123456701234UL;',
        '        words[2]=0765432107654UL;words[3]=0222222222222UL;',
        '        switch(i) {',
    ]
    for i, (pos, off, kind) in enumerate(cases):
        lines += [
            '        case %d:' % i,
            '            p=%d;' % pos,
            ('            ptr=0765432000000UL | (((unsigned long)&words[1]'
             '-(0%oUL))&0777777UL);' % (off & 0o777777)),
            '            pointer_word=ptr;',
            '            probe_%d(%s,v);break;' %
            (i, '&pointer_word' if kind == 'nested' else '&words[1]')]
    lines += [
        '        default:return 1;', '        }',
        '        mask=(1UL<<(36-p))-1;',
        '        first=(0123456701234UL&~mask)|(v>>p);',
        '        mask=~((1UL<<(36-p))-1);',
        '        second=(0765432107654UL&~mask)|(v<<(36-p));',
        '        if(words[1]!=first || words[2]!=second ||',
        '           words[0]!=0111111111111UL || words[3]!=0222222222222UL ||',
        '           pointer_word!=ptr)return 1;',
        '    }',
        '    fail_id=0;return 0;', '}',
    ]
    return '\n'.join(lines)+'\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'old-prefix', 'semantic', 'work', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=4)
    a = p.parse_args()
    prior = json.loads(PARENT.read_text())
    semantic = json.loads(a.semantic.read_text())
    require(semantic['parent_sha256'] == sha(PARENT), 'semantic parent mismatch')
    for n, h in semantic['source_sha256'].items():
        require(sha(ROOT.parent / n) == h, 'source drift ' + n)
    w = a.work.resolve()
    w.mkdir()
    gdb = Path(shutil.which('gdb')).resolve()
    prefixes = {'candidate': a.prefix.resolve(), 'old': a.old_prefix.resolve()}
    compilers = {}
    environments = {}
    archives = {}
    for ver, prefix in prefixes.items():
        cc1 = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
        require(sha(cc1) == semantic['cc1_sha256'][ver], 'cc1 identity')
        compilers[ver] = cc1
        env = dict(os.environ, PDP10_PREFIX=str(prefix),
                   TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
        for n in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
            env.pop(n, None)
        environments[ver] = env
        for n,h in prior['tools_sha256'].items():
            require(sha(prefix / 'bin' / n)==h, 'tool drift ' + n)
        lib = cc1.parent
        for n,h in prior['archive_sha256'].items():
            require(sha(lib/n)==h, 'archive drift ' + n)
            archives[n]=O['archive'](lib/n)
    crt, abort = w/'crt.dobj', w/'abort.dobj'
    for obj, src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        L['run']([prefixes['candidate']/'bin/das','-F','-C','-O',obj,src],
                 w/(obj.stem+'.log'),environments['candidate'])

    def task(job):
        ver,bits,arch,opt=job
        old=ver=='old'
        cases=[OLD_CASE] if old else CASES
        prefix=prefixes[ver]; env=environments[ver]; bin=prefix/'bin'
        lib=compilers[ver].parent
        d=w/('%s-%d-%s-%s'%job);d.mkdir()
        (d/'probe.c').write_text(probe_source(cases),encoding='ascii')
        (d/'inject.gdb').write_text(script(cases,bits,arch,opt,old),encoding='ascii')
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x','inject.gdb',compilers[ver]],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=90)
        trace=(d/'gdb.log').read_text()
        require('exited normally' in trace and 'INJECT_DONE %d'%len(cases) in trace,
                'injection witness ' + d.name)
        require(trace.count('\nINJECT ')==len(cases), 'injection count')
        (d/'oracle.c').write_text(oracle(cases),encoding='ascii')
        with (d/'compile.log').open('wb') as log:
            subprocess.run([bin/'pdp10-dec-none-gcc','-march='+arch,
                            '-mlong-long-%dbit'%bits,'-std=c99','-'+opt,
                            '-fno-builtin','-fno-common','-ffreestanding',
                            '-S','oracle.c','-o','oracle.s'],cwd=d,env=env,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        objects=[crt,d/'probe.dobj',d/'oracle.dobj',abort]
        for name in ('probe','oracle'):
            L['run']([bin/'das','-F','-C','-O',d/(name+'.dobj'),d/(name+'.s')],
                     d/(name+'-assemble.log'),env)
        raw='raw72/' if bits==72 else ''
        libc=raw+'freestanding/libp10c-v2.a'
        libgcc=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000',
                  '-o',d/'guest.dxr','-M',d/'guest.map',*objects,
                  lib/libc,lib/libgcc],d/'link.log',env)
        addr,link=C['replay'](objects,{n:archives[n] for n in (libc,libgcc)},d,(),False)
        expected=(1,1) if old else (0,0)
        logs=guest(bin,d,addr,env,expected,False)
        print('PASS',d.name,expected,flush=True)
        return dict(version=ver,bits=bits,arch=arch,opt=opt,
                    cases=[list(x) for x in cases],expected=list(expected),
                    artifacts={n:sha(d/n) for n in ('probe.c','probe.s','probe.dobj',
                        'inject.gdb','gdb.log','oracle.c','oracle.s','oracle.dobj')},
                    **link,**logs)
    jobs=[('candidate',b,arch,opt) for b in (71,72)
          for arch in ('base','pdp6') for opt in ('O0','O2','Os')]
    jobs += [('old',71,'pdp6','O2')]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(task,jobs))
    for n,h in semantic['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'publication drift '+n)
    for ver,cc1 in compilers.items():
        require(sha(cc1)==semantic['cc1_sha256'][ver],'compiler drift')
    result=dict(schema='gcc-pdp6-packed-split-injection-v200b',
                semantic_sha256=sha(a.semantic),parent_sha256=sha(PARENT),
                script_sha256=sha(Path(__file__)),gdb_sha256=sha(gdb),
                cc1_sha256=semantic['cc1_sha256'],rows=rows,
                candidate_cases=len(CASES),guest_runs=2*len(rows),
                natural_producer_proven=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'injected links;',result['guest_runs'],'guest runs')


if __name__=='__main__':
    main()
