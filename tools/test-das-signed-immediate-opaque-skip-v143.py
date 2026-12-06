#!/usr/bin/env python3
"""Replay optimized DAS output, both phases and DOBJ/DLINK, on PDP-6.

The direct DXR V1 path is independently relocated to a fixed V2 image
for the AAP batch loader; compare every initialized word with the
actual DXRCONVERT SIMH deposit stream. The linked path executes the
real DLINK output. I/O skip checks are encoding-only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'misc/das/dxr-signed-immediate-opaque-skip-v143.s'
HALF = (1 << 18) - 1
MASK = (1 << 36) - 1
BASE = 0o1000
EXPECTED = [
    0o1000004, 6, HALF, HALF << 18, (-HALF) & MASK, HALF,
    4, 2, 1, 1, 1 << 18, 5,
    *([0o11] * 8), 7, 2, 0o11,
]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def words(p):
    data = p.read_bytes()
    require(len(data) % 8 == 0, 'partial container')
    result = [v for (v,) in struct.iter_unpack('<Q', data)]
    require(all(v <= MASK for v in result), 'noncanonical container')
    return result


def write_words(p, values):
    p.write_bytes(b''.join(struct.pack('<Q', v) for v in values))


def run(args, log):
    r = subprocess.run([str(x) for x in args], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=60)
    log.write_text(r.stdout, encoding='ascii', errors='backslashreplace')
    require(r.returncode == 0, 'command failed: ' + str(log))
    return r.stdout


def labels(p):
    return {name: int(value, 8) for name, value in
            (line.split() for line in p.read_text().splitlines())}


def fix_direct(image, fixed, deposits):
    """Relocate V1 RH18 and transport it as fixed V2, no code rewriting."""
    w = words(image)
    n, bss = w[1] >> 18, w[1] & HALF
    require(w[0] >> 18 == 0o447062 and len(w) == 2 + n + (n+35)//36,
            'unexpected direct DXR')
    data = w[2:2+n]
    rel = w[2+n:]
    for i, v in enumerate(data):
        if rel[i//36] & (1 << (35-i%36)):
            data[i] = (v & ~HALF) | (((v & HALF) + BASE) & HALF)
    emitted = {int(a,8): int(v,8) for a,v in
               re.findall(r'^deposit\s+([0-7]+)\s+([0-7]+)$',
                          deposits.read_text(), re.M | re.I)}
    require(all(emitted.get(BASE+i) == v for i,v in enumerate(data)),
            'V1 relocation differs from DXRCONVERT')
    write_words(fixed, w[:2] + [(n<<18)|0o647022] + data + [0]*len(rel))
    return n


def guests(tools, path, image, direct, address):
    entry = BASE + (words(image)[0] & HALF)
    simh = path/'guest.simh'
    run([tools/'dxrconvert','--simh','-b','1000','--no-go',image,simh],
        path/'convert.log')
    fixed = image
    if direct:
        fixed = path/'fixed-v143.dxr'
        n = fix_direct(image, fixed, simh)
    else:
        n = words(image)[1] >> 18
    req = path/'aap.req'
    req.write_text('P10RUN_BATCH_V1\n%s\n1000\n%o\n100000\n%s\n' %
                   (fixed,entry,'\n'.join('%o'%(address+i) for i in range(len(EXPECTED)))),
                   encoding='ascii')
    a = run([tools/'pdp6-aap-batch-v1',req],path/'aap.log')
    require(a.startswith('P10RUN_STOP_V1 HALT '),'AAP did not halt')
    av = [int(v,8) for v in re.findall(r'^P10RUN_WORD_V1 \d+ [0-7]+ ([0-7]+)$',a,re.M)]
    ini = path/'simh.ini'
    ini.write_text('do %s\ndeposit PC %o\nstep 100000\n%s\nquit\n' %
                   (simh,entry,'\n'.join('examine %o'%(address+i) for i in range(len(EXPECTED)))),
                   encoding='ascii')
    s = run([tools/'pdp6',ini],path/'simh.log')
    require('HALT instruction, PC: 000000' in s,'SIMH did not halt')
    sv = [int(v,8) for v in re.findall(r'^[0-7]+:\s+([0-7]+)\s*$',s,re.M)]
    require(len(av)==len(EXPECTED) and av==sv,'model disagreement or missing results')
    return n,av


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('old-das','das','prefix','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    tools=a.prefix.resolve()/'bin'
    results=[]
    for version,das in (('old',a.old_das.resolve()),('new',a.das.resolve())):
        for mode,flags in (('direct-plain',[]),('direct-fold',['-F']),
                           ('direct-pipe',['-F','-P']),('object-plain',['-C']),
                           ('object-fold',['-C','-F'])):
            d=w/(version+'-'+mode);d.mkdir()
            image=d/'guest.dxr';mapping=d/'guest.map'
            direct=mode.startswith('direct')
            if direct:
                run([das,'-B',*flags,'-L',mapping,'-O',image,FIXTURE],d/'assemble.log')
                address=BASE+labels(mapping)['results_v143']
            else:
                obj=d/'guest.dobj'
                run([das,'-B',*flags,'-O',obj,FIXTURE],d/'assemble.log')
                run([tools/'dlink','-b','01000','-o',image,'-M',mapping,obj],d/'link.log')
                address=labels(mapping)['results_v143']
            n,actual=guests(tools,d,image,direct,address)
            bad=[i for i,(x,y) in enumerate(zip(actual,EXPECTED)) if x!=y]
            if version=='new' or 'plain' in mode:
                require(not bad,'unexpected result mismatch '+str((version,mode,bad)))
            else:
                require(bad==list(range(10))+list(range(12,19))+[22],
                        'old mismatch domain changed '+str((mode,bad)))
            results.append(dict(version=version,mode=mode,words=n,actual=actual,
                                mismatches=bad,image_sha256=sha(image)))
            print(version,mode,'words',n,'mismatches',bad,flush=True)
    for v in ('old','new'):
        require((w/(v+'-direct-fold/guest.dxr')).read_bytes()==
                (w/(v+'-direct-pipe/guest.dxr')).read_bytes(),'phase mode mismatch')
    new={r['mode']:r for r in results if r['version']=='new'}
    require(new['direct-fold']['words']<new['direct-plain']['words'] and
            new['object-fold']['words']<new['object-plain']['words'],
            'positive folding control lost')
    # I/O can skip but is not part of a user-mode GCC guest. Check the
    # actual emitted words without issuing a device instruction.
    io=w/'io-skip-v143.s'
    io.write_text('.text\n.entry start\nstart: setz 0,\n' +
                  ''.join('%s 0,0\n movei 1,1\n addi 1,2\n' % op
                          for op in ('BLKI','BLKO','CONSZ','CONSO')) +
                  'halt\n',encoding='ascii')
    io_counts={}
    for v,das in (('old',a.old_das.resolve()),('new',a.das.resolve())):
        image=w/(v+'-io.dxr')
        run([das,'-K','-F','-O',image,io],w/(v+'-io.log'))
        io_counts[v]=words(image)[1]>>18
    require(io_counts=={'old':10,'new':14},'I/O guard control '+str(io_counts))
    record=dict(schema='das-signed-immediate-opaque-skip-v143',
                fixture_sha256=sha(FIXTURE),tool_sha256=sha(Path(__file__)),
                das_sha256=sha(a.das),das2_sha256=sha(a.das.with_name('das2')),
                old_das_sha256=sha(a.old_das),old_das2_sha256=sha(a.old_das.with_name('das2')),
                tools_sha256={k:sha(tools/k) for k in ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
                expected=EXPECTED,results=results,io_words=io_counts)
    with (w/'results-v143.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('10 mode cells / 20 guest runs; signed and opaque skip controls PASS')


if __name__=='__main__':
    main()
