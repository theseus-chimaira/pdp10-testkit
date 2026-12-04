#!/usr/bin/env python3
"""Direct raw-72 libgcc arithmetic and checked overflow oracles.

Use real archive providers and independently replay the linked image.
Require the v39 raw72 multilib and ABI-aware p10run.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import runpy
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'tools/test-gcc-raw72-div-v36.py'))
trapref = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-trapv-v20.py'))
pair, signed, audit, assembly, verify = (ref[k] for k in
    ('pair','signed','audit','assembly','verify'))
NAME = 'raw72-runtime-v38'
MASK, SIGN = ref['MASK'], ref['SIGN']
BACKENDS = (('pdp6','aap'),('pdp6','simh'),('ka10','simh'),('ki10','simh'))


def cases():
    rows = {}
    def add(name, args, result):
        rows.setdefault('__'+name, []).append((args, result))
    vals = (0,1,2,3,(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-1,
            1<<36,(1<<36)+1,SIGN-1,SIGN,SIGN+1,MASK-1,MASK)
    rng = random.Random(3801)
    pairs = [(a,b) for a in vals for b in vals]
    pairs += [(rng.getrandbits(72),rng.getrandbits(72)) for _ in range(96)]
    for _ in range(32):
        a,b = rng.getrandbits(72),rng.getrandbits(36)
        pairs += [(a,b),(b,a),((a>>36<<36)|(1<<35),b)]
    for a,b in pairs:
        x,y = signed(a),signed(b)
        args = pair(a)+pair(b)
        add('muldi3',args,pair(a*b))
        add('cmpdi2',args,(1+int(x>y)-int(x<y),))
        add('ucmpdi2',args,(1+int(a>b)-int(a<b),))
        for name,result in [('addvdi3',x+y),('subvdi3',x-y),('mulvdi3',x*y)]:
            if -SIGN <= result < SIGN:
                add(name,args,pair(result))
    for a in vals+tuple(rng.getrandbits(72) for _ in range(24)):
        x = signed(a)
        add('negdi2',pair(a),pair(-a))
        if x != -SIGN:
            add('negvdi2',pair(a),pair(-x))
            add('absvdi2',pair(a),pair(abs(x)))
        for n in (0,1,18,34,35,36,37,69,70,71):
            add('ashldi3',pair(a)+(n,),pair(a<<n))
            add('ashrdi3',pair(a)+(n,),pair(x>>n))
            add('lshrdi3',pair(a)+(n,),pair(a>>n))
    for a in (0, MASK)+tuple(1<<n for n in range(72)):
        add('ffsdi2',pair(a),pair((a&-a).bit_length()))
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=8)
    ap.add_argument('--kind',choices=('all','direct','overflow','compiler'),default='all')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-raw72-runtime-v38.',dir=tmp))
    active=prepare_script_prefix(work,prefix,'gcc')
    env=dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    libgcc=Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc',
        '-mlong-long-72bit','-print-libgcc-file-name'],env=env,text=True).strip())
    archives={'libgcc':audit.archive(libgcc),'libc':audit.archive(libgcc.parent/'freestanding/libp10c-v2.a')}
    print('Evidence:',work,flush=True)
    print('libgcc',archives['libgcc']['sha256'],flush=True)
    rows=cases()
    tasks=[(sym,cpu,emu) for sym in rows for cpu,emu in BACKENDS]

    def run(task):
        sym,cpu,emu=task
        path=work/('-'.join(task)); path.mkdir()
        src=path/'oracle-v38.s'; src.write_text(assembly(sym,rows[sym]),encoding='ascii')
        rd=path/'run'
        with (path/'run.log').open('w') as log:
            proc=subprocess.run([prefix/'bin/p10run','--machine',cpu,
                '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--mode','deposit','--exec-mode','step',
                '--step-limit','6000000','--timeout','90','--workdir',rd,
                '--name',NAME,'--expect','__test_exit=0',
                '--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],
                env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True); return False
        verify(rd,archives,(sym,),libgcc,NAME)
        print('PASS',sym,cpu,emu,len(rows[sym]),'calls',flush=True)
        return True
    def checked_run(task):
        tag,cpu,emu,src,trap,symbols,opt,arch = task
        path=work/tag; path.mkdir()
        asm=src
        with (path/'run.log').open('w') as log:
            if opt is not None:
                asm=path/'test-v38.s'
                proc=subprocess.run([prefix/'bin/pdp10-dec-none-gcc',
                    '-march='+arch,'-mlong-long-72bit','-ftrapv','-'+opt,
                    '-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT)
                if proc.returncode:
                    print('FAIL compile',path,flush=True); return False
            rd=path/'run'
            proc=subprocess.run([prefix/'bin/p10run','--machine',cpu,
                '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--mode','deposit','--exec-mode','step',
                '--step-limit','6000000','--timeout','90','--workdir',rd,
                '--name',NAME,'--expect','__test_exit='+str(int(trap)),
                '--expect','trap_seen=1',ROOT/'support/crt0.s',asm],
                env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True); return False
        verify(rd,archives,(*symbols,'abort'),libgcc,NAME)
        # Only the CRT and actual archive abort may halt.  An unexpected
        # normal return in a trapping case records 2, not the CRT's 1.
        w=audit.words(rd/(NAME+'.dxr'))
        addresses=dict((n,int(a,8)) for n,a in (line.split() for line in
                       (rd/(NAME+'.map')).read_text().splitlines()))
        halts={0o1000+i for i,x in enumerate(w[3:3+(w[2]>>18)])
               if x>>23==0o254*16+4}
        assert len(halts)==2 and addresses['abort'] in halts
        return True

    result=[]
    if args.kind in ('all','direct'):
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            direct=list(ex.map(run,tasks))
        print('%d/%d helper configurations; %d calls per backend' %
              (sum(direct),len(direct),sum(map(len,rows.values()))),flush=True)
        result.extend(direct)

    if args.kind in ('all','overflow'):
        # Call each checked helper directly at overflowing boundaries.
        overflow=[]
        helpers={'add':'addvdi3','sub':'subvdi3','mul':'mulvdi3',
                 'neg':'negvdi2','abs':'absvdi2'}
        for i,(name,a,b,_,trap,_) in enumerate(trapref['cases'](72)):
            if not trap or name not in helpers:
                continue
            sym='__'+helpers[name]
            args_words=pair(a)+(pair(b) if name in ('add','sub','mul') else ())
            lines=['.text','.globl main','main:', ' movei 1,1',
                   ' movem 1,trap_seen']
            lines.extend(' move %o,[0%o]'%(ac,value)
                         for ac,value in enumerate(args_words,1))
            lines+=[' pushj 17,'+sym,' movei 1,2',' popj 17,',
                    '.bss','.globl __test_exit,trap_seen',
                    '__test_exit: .block 1','trap_seen: .block 1']
            src=work/('overflow-%02d-%s-v38.s'%(i,name))
            src.write_text('\n'.join(lines)+'\n',encoding='ascii')
            overflow.extend((src.stem+'-'+cpu+'-'+emu,cpu,emu,src,True,
                             (sym,),None,None) for cpu,emu in BACKENDS)
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            direct_traps=list(ex.map(checked_run,overflow))
        print('%d/%d direct overflow configurations'%(sum(direct_traps),len(direct_traps)),flush=True)
        result.extend(direct_traps)

    if args.kind in ('all','compiler'):
        configs=(('base','pdp6','aap'),('pdp6','pdp6','aap'),
                 ('pdp6','pdp6','simh'),('ka10','ka10','simh'),('ki10','ki10','simh'))
        compiled=[]
        for i,case in enumerate(trapref['cases'](72)):
            name,a,b,expr,trap,expected=case
            src=work/('compiler-%02d-%s-v38.c'%(i,name))
            text=trapref['source'](72,case)
            if name.startswith('discard-'):
                text=text.replace('{ (void)','{ trap_seen=1; (void)',1)
            else:
                text=text.replace('{ return ','{ trap_seen=1; return ',1)
            if trap:
                text=text.replace('return 1; }','return 2; }')
            assert 'trap_seen=1;' in text
            src.write_text(text,encoding='ascii')
            compiled.extend((src.stem+'-'+arch+'-'+emu+'-'+opt,cpu,emu,
                             src,trap,(),opt,arch) for arch,cpu,emu in configs
                            for opt in ('O0','O1','O2','Os'))
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            compiled_results=list(ex.map(checked_run,compiled))
        print('%d/%d compiled checked configurations'%(sum(compiled_results),len(compiled_results)),flush=True)
        result.extend(compiled_results)
    return int(not all(result))


if __name__=='__main__':
    raise SystemExit(main())
