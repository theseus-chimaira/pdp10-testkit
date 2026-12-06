#!/usr/bin/env python3
"""Direct native 71-bit libgcc calls, without test runtime substitutes.

Each helper has a separate guest so one failure cannot hide another.
Compare physical result words, callee-save ACs and SP against independent
host integer oracles. Verify the provider by replaying the real link.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'misc/compat/test-wide-float-abi-v59s.py'))
pair, floating = ref['pair'], ref['floating']
B, LIMIT, MASK = 1 << 35, 1 << 71, (1 << 36)-1
spec = importlib.util.spec_from_file_location('runtime_audit_v7', Path(__file__).with_name('audit-pdp6-gcc-price-forms-v7.py'))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def cases():
    rows = {}

    def add(symbol, args, result):
        rows.setdefault(symbol, []).append((args, result))

    for a,b in [(0,1),(1,1),(MASK,1),(MASK,3),(B,1),(B,3),
                (MASK,B),(B,B+1),(MASK,MASK),(B-1,7)]:
        add('__udivsi3',(a,b),(a//b,))
        add('__umodsi3',(a,b),(a%b,))
    for n in (0,1,-1,17,-17,B-1,B,B+1,-B,-B-1,-LIMIT//2,LIMIT//2-1,
              1<<69,(1<<69)+(1<<42)+1):
        for fmt,precision in [('sf',27),('df',62)]:
            bits,rounded = floating(n,precision)
            add('__floatdi'+fmt,pair(n),bits)
            if -LIMIT//2 <= rounded < LIMIT//2:
                add('__fix'+fmt+'di',bits,pair(rounded))
            if fmt=='df':
                add('__kcc_floatdidf',pair(n),bits)
                if -LIMIT//2 <= rounded < LIMIT//2:
                    add('__kcc_fixdfdi',bits,pair(rounded))
            bits,rounded = floating(n%LIMIT,precision)
            add('__floatundi'+fmt,pair(n),bits)
            if rounded < LIMIT:
                add('__fixuns'+fmt+'di',bits,pair(rounded))
            if -B <= n < B:
                bits,rounded = floating(n,precision)
                add('__floatsi'+fmt,(n&MASK,),bits)
                if -B <= rounded < B:
                    add('__fix'+fmt+'si',bits,(rounded&MASK,))
            bits,rounded = floating(n&MASK,precision)
            symbol = '__floatunssisf' if fmt=='sf' else '__floatunsidf'
            add(symbol,(n&MASK,),bits)
            if rounded <= MASK:
                add('__fixuns'+fmt+'si',bits,(rounded,))
    for a in (0,1,-1,B-1,B,B+1,-B,-B-1,1<<69,-LIMIT//2,LIMIT//2-1):
        add('__negdi2',pair(a),pair(-a))
        add('__ffsdi2',pair(a),pair(((a%LIMIT)&-(a%LIMIT)).bit_length()))
        for n in (0,1,18,34,35,36,37,69,70):
            add('__ashldi3',pair(a)+(n,),pair(a<<n))
            add('__ashrdi3',pair(a)+(n,),pair(a>>n))
            add('__lshrdi3',pair(a)+(n,),pair((a%LIMIT)>>n))
        for b in (0,1,-1,B-1,B,B+1,-B-1):
            add('__muldi3',pair(a)+pair(b),pair(a*b))
            add('__cmpdi2',pair(a)+pair(b),(int(a>b)-int(a<b)+1,))
            add('__ucmpdi2',pair(a)+pair(b),(int(a%LIMIT>b%LIMIT)-int(a%LIMIT<b%LIMIT)+1,))
    # Exercise every possible first-set bit, including the sign-copy seam.
    for n in range(71):
        add('__ffsdi2',pair(1<<n),pair(n+1))
    return rows


def assembly(symbol, rows):
    lines = ['.text','.globl main','main:',' movem 17,saved_sp']
    for ac in range(8,15):
        lines.append(' movei %o,%o' % (ac,100+ac))
    for i,(args,result) in enumerate(rows,1):
        lines += [' movei 1,%o'%i,' movem 1,fail_id']
        for ac,value in enumerate(args,1):
            lines.append(' move %o,[0%o]'%(ac,value&MASK))
        lines.append(' pushj 17,'+symbol)
        for ac,value in enumerate(result,1):
            lines += [' came %o,[0%o]'%(ac,value&MASK),' jrst failed']
        for ac in range(8,15):
            lines += [' came %o,[0%o]'%(ac,100+ac),' jrst failed']
        lines += [' came 17,saved_sp',' jrst failed']
    lines += [' setzm fail_id',' setz 1,',' popj 17,','failed:',
              ' movei 1,1',' popj 17,','.bss','.globl fail_id',
              'fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(lines)+'\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=8)
    ap.add_argument('--emulator',choices=('aap','simh'),default='aap')
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-pdp6-runtime-abi-v30.',dir=tmp))
    active = prepare_script_prefix(work,prefix,'gcc')
    env = dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    libgcc = Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc',
                       '-march=pdp6','-print-libgcc-file-name'],env=env,text=True).strip())
    archives = {'libc':audit.archive(active/'lib/libc.a'), 'libgcc':audit.archive(libgcc)}
    print('Evidence:',work,flush=True)
    for key,a in archives.items():
        print(key,a['sha256'],flush=True)

    def run(item):
        symbol,rows = item
        path = work/symbol
        path.mkdir()
        src = path/'oracle-v30.s'
        src.write_text(assembly(symbol,rows),encoding='ascii')
        run_dir = path/'run'
        with (path/'run.log').open('w') as log:
            proc = subprocess.run([prefix/'bin/p10run','--machine','pdp6',
                '--emulator',args.emulator,'--mode','deposit','--exec-mode','step',
                '--step-limit','3000000','--timeout','18','--workdir',run_dir,
                '--name','runtime-v30','--expect','__test_exit=0','--expect','fail_id=0',
                ROOT/'support/crt0-upstream-v1.s',src],env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',symbol,path/'run.log',flush=True)
            return False
        roots = [audit.object_data(audit.words(p)) for p in sorted(run_dir.glob('p10run-*.dobj'))]
        objects,selected,defs = audit.resolve(roots,archives)
        provider = 'libc' if symbol.startswith('__kcc_') else 'libgcc'
        audit.require((provider,archives[provider]['index'][symbol]) in selected,
                      'helper did not come from expected archive: '+symbol)
        tw,dw,bw,addresses,image = audit.replay_image(objects,defs,0o1000)
        actual = dict((s,int(a,8)) for s,a in (line.split() for line in (run_dir/'runtime-v30.map').read_text().splitlines()))
        w = audit.words(run_dir/'runtime-v30.dxr')
        audit.require(actual==addresses and w[0]&audit.HALF==0
                      and audit.replay_entry(objects,addresses,0o1000,tw+dw)==0o1000
                      and w[2]>>18==tw and w[1]>>18==tw+dw
                      and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image,
                      'linked image mismatch: '+symbol)
        print('PASS',symbol,len(rows),'calls',flush=True)
        return True

    rows=cases()
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        results=list(ex.map(run,sorted(rows.items())))
    print('%d/%d helper tests, %d oracle calls' % (sum(results),len(results),sum(map(len,rows.values()))))
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
