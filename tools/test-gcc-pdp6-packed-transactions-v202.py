#!/usr/bin/env python3
"""Check physical target-word request pulses, not merely final RAM values.

Instrument an isolated copy of the exact AAP batch adapter. The
observer never modifies simulated memory or registers. Marker writes
delimit one C access each. Reads of instruction/literal/stack words
outside the watched objects are irrelevant to this contract.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-PACKED-SYMBOL-FINAL-20261206-V201A.json'
FIXTURE = ROOT/'tests/semantic/regression/gcc-pdp6-packed-transactions-v202.c'
V = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest = (V[k] for k in ('C','O','sha','require','L','guest'))


def observer(w, canonical=False):
    """Build the existing pulse observer for the selected source identity.

    Historical manifests keep their original names and identity checks.
    Current replay selects the canonical source names explicitly.
    """
    suffix = '' if canonical else '-v1'
    core_name = 'apr-batch-core' + suffix + '.c'
    adapter_name = 'pdp6-aap-batch' + suffix + '.c'
    header_name = 'p10run-batch' + suffix + '.h'
    repo=ROOT.parent
    source=repo/'pdp6'
    tools=repo/'daimos-tools'
    core=(source/'emu/apr.c').read_text()
    require(core.startswith('#include "pdp6.h"\n'),'CPU source header')
    core=core.removeprefix('#include "pdp6.h"\n')
    core,n=re.subn(r'(\t+)p = apr->pulse;\n',
                  r'\1p = apr->pulse;\n\1if (p && !batch_pulse(apr, p->p)) goto batch_done;\n',core)
    require(n==2,'CPU dispatch sites')
    anchor='\tapr->c = apr->n;\n\ttracestate(apr);'
    require(core.count(anchor)==1,'state commit')
    core=core.replace(anchor,'batch_done:\n'+anchor)
    (w/core_name).write_text(core,encoding='ascii')
    adapter=(tools/adapter_name).read_text()
    # Read only the request signals and relocated word address.
    # No timing or memory changes; marker and object ranges are explicit.
    anchor='    if (perf)\n        perf_pulse(apr, p);'
    require(adapter.count(anchor)==1,'observer anchor')
    adapter=adapter.replace(anchor,'''    if (p == &mc_rq_1) {
        unsigned int a = ((unsigned int)apr->rla << 10) | (apr->ma & 01777);
        if (!(apr->membus.c12 & MEMBUS_MA_FMC_SEL1)
            && ((a >= watch_s && a < watch_s + 9)
                || (a >= watch_p && a < watch_p + 13) || a == watch_marker)) {
            fprintf(stderr, "WATCH202 %06o %u %u\\n",
                    a, (unsigned int)apr->mc_rd, (unsigned int)apr->mc_wr);
        }
    }
'''+anchor)
    anchor='static unsigned long used, limit, pulse_count, blt_words;'
    require(adapter.count(anchor)==1,'observer globals')
    adapter=adapter.replace(anchor,anchor+'\nstatic unsigned int watch_s, watch_p, watch_marker;')
    anchor='    debugfp = stderr;'
    require(adapter.count(anchor)==1,'observer setup')
    adapter=adapter.replace(anchor,'''    watch_s = strtoul(getenv("WATCH202_S"), NULL, 8);
    watch_p = strtoul(getenv("WATCH202_P"), NULL, 8);
    watch_marker = strtoul(getenv("WATCH202_M"), NULL, 8);
'''+anchor)
    a=w/'batch-watch-v202.c';a.write_text(adapter,encoding='ascii')
    inputs=[source/'emu/apr.c',tools/adapter_name,tools/header_name,
            source/'emu/mem.c',source/'emu/threading.c',source/'tools/pdp6common.c']
    inputs+=sorted((source/'emu').glob('*.h'))
    inputs+=sorted((source/'tools').glob('*.h'))
    hashes={str(p.relative_to(repo)):sha(p) for p in inputs}
    model=hashlib.sha256()
    for p in [w/core_name,a,*inputs]:
        model.update(p.read_bytes())
    model_id=model.hexdigest()
    exe=w/'pdp6-aap-watch-v202'
    cc=shlex.split(os.environ.get('CC','cc'))
    cmd=cc+['-DP10PERF_MODEL_ID="'+model_id+'"',
            '-DP10PERF_INTERLEAVE_ID="'+model_id+'"','-std=c99','-D_DEFAULT_SOURCE',
            '-O2','-Wno-parentheses','-ffunction-sections','-fdata-sections',
            '-I'+str(w),'-I'+str(source/'emu'),'-I'+str(tools),str(a),
            str(source/'emu/mem.c'),str(source/'emu/threading.c'),
            str(source/'tools/pdp6common.c'),'-Wl,--gc-sections','-lpthread','-lm','-o',str(exe)]
    L['run'](cmd,w/'observer-build.log',dict(os.environ))
    return exe,dict(input_sha256=hashes,generated_cpu_sha256=sha(w/core_name),
                    adapter_sha256=sha(a),model_id=model_id,observer_sha256=sha(exe))


def inspect(path,addr,old):
    groups=[];current=None
    for line in path.read_text().splitlines():
        if not line.startswith('WATCH202 '):
            continue
        m=re.fullmatch(r'WATCH202 ([0-7]{6}) ([01]) ([01])',line)
        require(m is not None,'malformed watch event')
        a,r,w=int(m[1],8),int(m[2]),int(m[3])
        if a==addr['phase']:
            # The compiler may clear the marker with SETZM, which
            # requests a read/write core cycle. Both marker instructions
            # must write; only the interval's target words are counted.
            require(w==1,'marker not a write')
            if current is None:current=[]
            else:groups.append(current);current=None
        elif current is not None:
            current.append((a,r,w))
    require(current is None and len(groups)==16,'marker interval count')
    expected=[]
    for i in range(4):
        for name,stride,width in (('watch_scalar',63,36),('watch_pair',99,72)):
            bit=45+stride*i
            first=addr[name]+bit//36
            crossing=bit%36!=0
            words=width//36+int(crossing)
            writes=[]
            for j in range(words):
                if crossing and (j==0 or j==words-1):
                    writes.append((first+j,1,0))
                elif old and width==36 and not crossing:
                    writes.append((first+j,1,0))
                writes.append((first+j,0,1))
            expected.extend([writes,[(first+j,1,0) for j in range(words)]])
    require(groups==expected,'unexpected physical requests: '+str([(i,x,y) for i,(x,y) in enumerate(zip(groups,expected)) if x!=y]))
    return groups


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','semantic','semantic-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    semantic=json.loads(a.semantic.read_text())
    require(semantic['parent_sha256']==sha(PARENT),'parent identity')
    for n,h in semantic['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for ver,prefix in (('candidate',a.prefix),('old',a.old_prefix)):
        lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
        require(sha(lib/'cc1')==semantic['cc1_sha256'][ver],'cc1 identity')
        for n,h in prior['tools_sha256'].items():
            require(sha(prefix/'bin'/n)==h,'tool drift '+n)
        for n,h in prior['archive_sha256'].items():
            require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    exe,model=observer(a.work)
    env=dict(os.environ,PDP10_PREFIX=str(a.old_prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    rows=[r for r in semantic['rows'] if r['fixture']==FIXTURE.name]
    require(len(rows)==16,'candidate grid')
    def task(row):
        bits,arch,opt=(row[k] for k in ('bits','arch','opt'))
        d=a.semantic_work/('candidate-%d-%s-%s-%s'%(bits,arch,opt,FIXTURE.stem))
        for file,key in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('oracle.c','input_sha256')):
            require(sha(d/file)==row[key],'candidate artifact '+file)
        addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
        result=a.work/('candidate-%d-%s-%s.log'%(bits,arch,opt))
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],
               WATCH202_M='%o'%addr['phase'])
        L['run']([exe,d/'batch-v196.txt'],result,e)
        text=result.read_text()
        require('P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[n]) in text
                for i,n in enumerate(('__test_exit','fail_id'))),'observer guest result')
        groups=inspect(result,addr,False)
        return dict(bits=bits,arch=arch,opt=opt,image_sha256=row['image_sha256'],
                    log_sha256=sha(result),groups=groups)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(task,rows))
    # Reproduce the extra aligned read with the old compiler. Same
    # fixture and independent value oracle still pass on both models.
    old=a.work/'old-71-pdp6-O2';old.mkdir()
    bin=a.old_prefix/'bin';lib=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    (old/'oracle.c').write_bytes(FIXTURE.read_bytes())
    cmd=[bin/'pdp10-dec-none-gcc','-march=pdp6','-mlong-long-71bit','-O2','-std=c99',
         '-fno-builtin','-fno-common','-ffreestanding','-S',old/'oracle.c','-o',old/'oracle.s']
    L['run'](cmd,old/'compile.log',env)
    L['run']([bin/'das','-F','-C','-O',old/'oracle.dobj',old/'oracle.s'],old/'assemble.log',env)
    objs=[a.semantic_work/'crt.dobj',old/'oracle.dobj',a.semantic_work/'abort.dobj']
    keys=('freestanding/libp10c-v2.a','pdp6/libgcc.a')
    L['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',old/'guest.dxr',
              '-M',old/'guest.map',*objs,*[lib/n for n in keys]],old/'link.log',env)
    addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},old,(),False)
    logs=guest(bin,old,addr,env,(0,0),False)
    e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],
           WATCH202_M='%o'%addr['phase'])
    result=old/'watch.log'
    L['run']([exe,old/'batch-v196.txt'],result,e)
    groups=inspect(result,addr,True)
    # The old trace must fail the repaired acceptance contract.
    try:inspect(result,addr,False)
    except ValueError:pass
    else:raise ValueError('old trace accepted')
    for n,h in model['input_sha256'].items():
        require(sha(ROOT.parent/n)==h,'observer input drift '+n)
    report=dict(schema='gcc-pdp6-packed-transactions-v202',parent_sha256=sha(PARENT),
                semantic_sha256=sha(a.semantic),script_sha256=sha(Path(__file__)),
                cc1_sha256=semantic['cc1_sha256'],observer=model,rows=results,
                old_control=dict(**link,**logs,groups=groups,log_sha256=sha(result)),
                candidate_intervals=16*len(results),old_aligned_read_reproduced=True,
                physical_hardware_claim=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 candidate traces, 256 marked intervals; old extra read reproduced')


if __name__=='__main__':
    main()
