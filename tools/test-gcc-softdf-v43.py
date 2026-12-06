#!/usr/bin/env python3
"""Preserve software D-format behavior across normalization and exponent wrap.

Use an independent exact rational oracle, with nearest-even rounding
and the established helper exponent-wrap policy. Retain the original
physical operand inventory. Verify both architecture and ABI archive
selections, physical result words, callee-saved registers, SP and replay.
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
ref = runpy.run_path(str(ROOT/'tools/test-gcc-softdf-v21.py'))
common = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
audit, assembly = common['audit'], common['assembly']
B, W, L = 1 << 35, (1 << 36)-1, 1 << 62


# Use the exact independent rational oracle, not the historical
# implementation-shaped alignment/packing model. Preserve the v43
# physical operand inventory, including arbitrary continuation bits.
exact = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-addneg-v88.py'))


def model(op,a,b=(0,0)):
    x,y=exact['m']['decode'](a,62),exact['m']['decode'](b,62)
    return exact['expected'](-x if op=='neg' else x+y if op=='add' else x-y)


def cases():
    rng=random.Random(4301)
    # Every mantissa leading-bit position, both signs, exponent edges,
    # and continuation signs that disagree with the high word.
    neg=set([(0,0),(0,B),(B,0),(W,W),(W,0),(0,W)])
    for bit in range(62):
        for exp in (0,1,128,255):
            packed=(exp<<62)|(1<<bit)
            for sign in (1,-1):
                hi,lo=divmod(sign*packed%(1<<71),B)
                neg.update(((hi,lo),(hi,lo|B)))
    neg.update((rng.getrandbits(36),rng.getrandbits(36)) for _ in range(128))
    rows={'neg':[((a),model('neg',a)) for a in sorted(neg)],'add':[],'sub':[]}
    pairs=[]
    # All exponent differences and both operand orders; cancellation,
    # rounding ties, sticky bits, zero and exponent-field boundaries.
    for delta in range(256):
        a=(255<<62)|(L-1);b=((255-delta)<<62)|((L>>1)+1)
        aw,bw=divmod(a,B),divmod(b,B)
        pairs.extend(((aw,bw),(bw,aw)))
    for bit in range(61):
        a=ref['value'](L>>1,129); b=ref['value']((L>>1)+(1<<bit),129)
        for x,y in ((a,b),(b,a),(a,-b),(-a,b),(-a,-b)):
            pairs.append((ref['encode'](x),ref['encode'](y)))
            for op,v in (('add',x+y),('sub',x-y)):
                expected=ref['encode'](v)
                if expected is not None:
                    assert model(op,ref['encode'](x),ref['encode'](y))==expected
    ns=sorted(neg)
    pairs.extend((rng.choice(ns),rng.choice(ns)) for _ in range(256))
    pairs.extend(((0,0),a) for a in ns[::19])
    pairs.extend((a,(0,0)) for a in ns[::19])
    for op in ('add','sub'):
        rows[op]=[(a+b,model(op,a,b)) for a,b in pairs]
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=5)
    ap.add_argument('--standalone-neg',action='store_true',help='require negation member without add/sub dependency')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-softdf-v43.',dir=tmp))
    active=prepare_script_prefix(work,prefix,'gcc')
    env=dict(os.environ,PDP10_PREFIX=str(active))
    archives={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            lib=Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],env=env,text=True).strip())
            rawlib=lib.parent if arch=='base' else lib.parent.parent.parent/'raw72'
            archives[bits,arch]={'libgcc':audit.archive(lib),'libc':audit.archive(active/'lib/libc.a' if bits==71 else rawlib/'freestanding/libp10c-v2.a')}
    rows=cases();print('Evidence:',work,flush=True);print('Cases:',{op:len(r) for op,r in rows.items()},flush=True)
    tasks=[(bits,cpu,emu,op,start) for bits in (71,72) for cpu,emu in (('pdp6','aap'),('pdp6','simh'),('ka10','simh'),('ki10','simh')) for op in rows for start in range(0,len(rows[op]),128)]
    def run(task):
        bits,cpu,emu,op,start=task;arch='pdp6' if cpu=='pdp6' else 'base';batch=rows[op][start:start+128];sym='__negdf2' if op=='neg' else '__%sdf3'%op
        path=work/('%d-%s-%s-%s-%04d'%task);path.mkdir();rd=path/'run';src=path/'oracle-v43.s';src.write_text(assembly(sym,batch),encoding='ascii')
        name='softdf-v43'
        with (path/'run.log').open('w') as log:
            proc=subprocess.run([prefix/'bin/p10run','--machine',cpu,'--emulator',emu,'--mode','deposit','--exec-mode','step','--step-limit','6000000','--timeout','45','--gcc-extra','-mlong-long-%dbit'%bits,'--workdir',rd,'--name',name,'--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',task,path/'run.log',flush=True);return False
        roots=[audit.object_data(audit.words(p)) for p in sorted(rd.glob('p10run-*.dobj'))];objects,selected,defs=audit.resolve(roots,archives[bits,arch]);lib=archives[bits,arch]['libgcc'];assert ('libgcc',lib['index'][sym]) in selected
        if args.standalone_neg and op=='neg':assert ('libgcc',lib['index']['__subdf3']) not in selected
        assert all(key=='libgcc' for key,off in selected)
        tw,dw,bw,addr,image=audit.replay_image(objects,defs,0o1000);actual={s:int(a,8) for s,a in (line.split() for line in (rd/(name+'.map')).read_text().splitlines())}
        w=audit.words(rd/(name+'.dxr'));assert actual==addr and w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image and audit.replay_entry(objects,addr,0o1000,tw+dw)==0o1000
        return True
    with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(run,tasks))
    print('%d/%d batches PASS; %d calls per ABI/backend'%(sum(results),len(tasks),sum(map(len,rows.values()))),flush=True)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
