#!/usr/bin/env python3
"""Compare real PDP-6 libc archive members with scalar reference routines.

Each caller performs exactly one operation. Host checks verify its returned
value and every physical source/destination word, including guard bytes.
Report full linked resident words and AAP logical ticks, not physical time.
Use --baseline-archive for paired historical measurements; the candidate is
selected from the installed compiler-owned archive by default.
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'misc/compat/libc-scalar-v58'
AUDIT = runpy.run_path(str(ROOT / 'tools/audit-pdp6-gcc-price-forms-v7.py'))
MASK = (1 << 36) - 1
MEMORY = ('memcpy', 'memset', 'memmove', 'memcmp')
STRINGS = ('strlen', 'strcmp', 'strncmp', 'strstr', 'strpbrk', 'strspn')


def command(args, log=None):
    p = subprocess.run(args, capture_output=True, text=True, timeout=60)
    if log is not None:
        log.write_text(p.stdout + p.stderr)
    if p.returncode:
        raise RuntimeError('%s\n%s\n%s' % (args, p.stdout, p.stderr))
    return p


def octword(n):
    return '0%012o' % (n & MASK)


def pack(values):
    return [sum(x << (27 - 9*j) for j, x in enumerate(values[i:i+4]))
            for i in range(0, len(values), 4)]


def ptr(label, offset):
    # Local canonical 9-bit pointer, with P=27,18,9,0 respectively.
    return '0%06o,,%s+0%o' % ((27-9*(offset%4))*4096+9*64,
                              label, offset//4)


def caller(op, args, result, src, dst, final_dst):
    lines = ['.text', '.globl __start', '.entry __start', '__start:',
             ' movei 17,stack-1', ' hrli 17,-20']
    lines += [' move %o,arg%d' % (i, i) for i in range(1, len(args)+1)]
    lines += [' pushj 17,'+op, ' movem 1,returned', ' halt', '.data']
    lines += ['arg%d: .word %s' % (i, arg) for i, arg in enumerate(args, 1)]
    lines += ['.globl expected', '.globl returned', 'expected: .word '+result,
              'returned: .word 0']
    initial, expected = {}, {}
    for label, before, after in [('src', src, src), ('dst', dst, final_dst)]:
        lines.append(label+':')
        for i, (v, want) in enumerate(zip(pack(before), pack(after))):
            sym = label+str(i)
            lines += ['.globl '+sym, sym+': .word '+octword(v)]
            initial[sym], expected[sym] = v, want
    lines += ['.bss', 'stack: .block 20']
    return '\n'.join(lines)+'\n', initial, expected


def memory_cases():
    lengths = (0, 1, 3, 4, 7, 15, 16, 17, 32, 63)
    for op in MEMORY:
        if op == 'memmove':
            pairs = ((0,0), (0,1), (1,0), (3,0), (4,0), (0,4),
                     (1,2), (2,1), (2,6), (6,2), (0,32), (32,0))
            for a, b in pairs:
                for n in (0, 1, 3, 4, 7, 16, 31, 48):
                    yield op, a, b, n, 'copy'
        elif op == 'memset':
            for a in range(4):
                for n in lengths:
                    yield op, a, 0o777 if a%2 else 0o400, n, 'fill'
        else:
            for a in range(4):
                for b in range(4):
                    for n in lengths:
                        modes = ('equal','first','last') if op=='memcmp' and n else ('equal',)
                        for mode in modes:
                            yield op, a, b, n, mode


def memory_fixture(case):
    op, a, b, n, mode = case
    src = [(i*13+129)&511 for i in range(80)]
    dst = [(i*19+73)&511 for i in range(80)]
    expected = dst[:]
    result = ptr('dst', a)
    if op == 'memcpy':
        expected[a:a+n] = src[b:b+n]
        args = [result, ptr('src', b), octword(n)]
    elif op == 'memset':
        expected[a:a+n] = [b&511]*n
        args = [result, octword(b), octword(n)]
    elif op == 'memmove':
        expected[a:a+n] = dst[b:b+n]
        args = [result, ptr('dst', b), octword(n)]
    else:
        dst[a:a+n] = src[b:b+n]
        if mode != 'equal' and n:
            i = 0 if mode=='first' else n-1
            dst[a+i] = (src[b+i]+1)&511
        expected = dst[:]
        x, y = dst[a:a+n], src[b:b+n]
        result = octword((x>y)-(x<y))
        args = [ptr('dst', a), ptr('src', b), octword(n)]
    return caller(op, args, result, src, dst, expected)


def string_cases():
    patterns = [([],[],0), ([65],[65],1), ([400,511,2],[400,511,3],3),
                ([511,400,1],[511,400,1,2],2), ([1,2]*15+[3],[1,2,3],31),
                ([1]*32,[2],32), ([1]*32,[1,1],33), ([400]*20+[1],[1,511],4),
                ([1,2,3,4],[2,4],0), ([1,2,3,4],[1,2],4),
                ([1,2,3],[1,2,3,4],8), ([2,3],[1,2,3],8)]
    for off in range(4):
        for s, p, n in patterns:
            for op in STRINGS:
                yield op, off, s, p, n


def string_fixture(case):
    op, off, s, p, n = case
    src = [333]*off+s+[0]
    src += [222]*((-len(src))%4)
    dst = [444]*((off+1)%4)+p+[0]
    dst += [111]*((-len(dst))%4)
    args = [ptr('src', off)]
    if op != 'strlen':
        args.append(ptr('dst', (off+1)%4))
    if op == 'strncmp':
        args.append(octword(n))
    if op == 'strlen':
        result = octword(len(s))
    elif op in ('strcmp','strncmp'):
        value = 0
        for i in range(n if op=='strncmp' else max(len(s),len(p))+1):
            a = s[i] if i<len(s) else 0
            b = p[i] if i<len(p) else 0
            value = a-b
            if value or not a:
                break
        result = octword(value)
    elif op == 'strspn':
        count = 0
        while count<len(s) and s[count] in p:
            count += 1
        result = octword(count)
    else:
        hits = [i for i in range(len(s)+1) if
                (s[i:i+len(p)]==p if op=='strstr' else i<len(s) and s[i] in p)]
        result = ptr('src', off+hits[0]) if hits else '0'
    return caller(op, args, result, src, dst, dst)


def prepare_refs(bin, work):
    libs = {}
    objects = []
    for op in MEMORY:
        source = REF / (op+('-v2' if op=='memcmp' else '-v1')+'.s')
        obj = work/(op+'-scalar-v58.dobj')
        command([bin/'das','-F','-C','-O',obj,source])
        objects.append(obj)
    arc = work/'scalar-memory-v58.a'
    command([bin/'darc','-o',arc,*objects])
    for op in MEMORY:
        libs[op,'scalar'] = arc
    for op in STRINGS:
        for cc in ('gcc','kcc'):
            source = REF/(op+'-v58.c')
            asm = work/(op+'-'+cc+'-v58.s')
            obj, arc = asm.with_suffix('.dobj'), asm.with_suffix('.a')
            flags = ([bin/'pdp10-dec-none-gcc','-S','-Os','-std=c99',
                      '-fno-builtin','-march=base','-mtune=166'] if cc=='gcc'
                     else [bin/'kcc','-S','-v=nostats','-x=pdp6','-m=gas'])
            command([*flags,'-o',asm,source])
            command([bin/'das','-F','-C','-O',obj,asm])
            command([bin/'darc','-o',arc,obj])
            libs[op,cc] = arc
    return libs


def execute(bin, work, case_id, op, fixture, variants, archives):
    work.mkdir()
    text, initial, expected = fixture
    source, obj = work/'caller-v58.s', work/'caller-v58.dobj'
    source.write_text(text, encoding='ascii')
    command([bin/'das','-F','-C','-O',obj,source])
    rows = []
    for variant, arc in variants:
        out = work/variant
        out.mkdir()
        image, mapping = out/'guest.dxr', out/'guest.map'
        command([bin/'dlink','-b','01000','-M',mapping,'-o',image,obj,arc])
        syms = {s:int(a,8) for s,a in (line.split() for line in mapping.read_text().splitlines())}
        words = AUDIT['words'](image)
        def linked(label):
            return words[3+syms[label]-0o1000]
        assert all(linked(k)==v for k,v in initial.items()), out
        checks = {'returned':linked('expected'), **expected}
        request = out/'batch-v58.txt'
        request.write_text('P10RUN_BATCH_V1\n%s\n1000\n%o\n1000000\n%s\n' %
                           (image, syms['__start'], '\n'.join('%o'%syms[k] for k in checks)))
        p = command([bin/'pdp6-aap-batch-v1',request],out/'guest.log')
        result = p.stdout.splitlines()
        stop = re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} ([1-9][0-9]*)',result[0])
        assert stop, (out,result[0])
        for i,(k,v) in enumerate(checks.items()):
            assert result[i+1]=='P10RUN_WORD_V1 %d %06o %012o'%(i,syms[k],v), (out,k,result[i+1],oct(v))
        h = re.search(r'^P10PERF_V2 ([0-9a-f]{64}) (\d+) (\d+)$',p.stderr,re.M)
        counts = re.findall(r'^P10PERF_OP_V1 [0-7]{3} (\d+) (\d+)$',p.stderr,re.M)
        assert h and 'P10PERF_END_V1' in p.stderr, out
        assert sum(int(n) for n,t in counts)==int(h[2]) and sum(int(t) for n,t in counts)==int(h[3]),out
        archive = archives[arc]
        member = archive['members'][archive['index'][op]]
        size = len(member['text'])+len(member['data'])+member['bss']
        resident = (words[1]>>18)+(words[1]&0o777777)
        rows.append((op,case_id,variant,size,resident,int(stop[1]),int(h[2]),int(h[3]),h[1]))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline-archive', type=Path)
    ap.add_argument('--candidate-archive', type=Path)
    ap.add_argument('--jobs', type=int, default=4)
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    bin = prefix/'bin'
    os.environ['P10PERF_AAP_V2'] = '1'
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='pdp6-libc-benchmark-v58.',dir=tmp))
    print('Evidence:',work,flush=True)
    candidate = (args.candidate_archive or prefix/'lib/kcc/freestanding/libp10c-v2.a').resolve()
    baseline = args.baseline_archive.resolve() if args.baseline_archive else None
    refs = prepare_refs(bin,work)
    archives = {p:AUDIT['archive'](p) for p in set(refs.values())|{candidate}|({baseline} if baseline else set())}
    tasks = []
    for i,case in enumerate(memory_cases()):
        op = case[0]
        variants = [('candidate',candidate),('scalar',refs[op,'scalar'])]
        if baseline:
            variants.insert(0,('baseline',baseline))
        tasks.append((str(i),op,memory_fixture(case),variants))
    for i,case in enumerate(string_cases()):
        op = case[0]
        variants = [('candidate',candidate),('gcc',refs[op,'gcc']),('kcc',refs[op,'kcc'])]
        tasks.append(('s%d'%i,op,string_fixture(case),variants))
    def run(task):
        case_id,op,fixture,variants=task
        return execute(bin,work/(op+'-'+case_id),case_id,op,fixture,variants,archives)
    rows = []
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        for i,result in enumerate(ex.map(run,tasks),1):
            rows.extend(result)
            if i%100==0:
                print(i,'/',len(tasks),'scenarios',flush=True)
    with (work/'results-v58.tsv').open('w',newline='') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(('routine','case','variant','member','resident','steps','intervals','ticks','model'))
        writer.writerows(rows)
    assert len({r[-1] for r in rows})==1
    print('PASS',len(rows),'executions',len(tasks),'scenarios',flush=True)


if __name__=='__main__':
    main()
