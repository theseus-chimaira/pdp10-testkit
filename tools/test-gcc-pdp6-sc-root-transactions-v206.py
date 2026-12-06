#!/usr/bin/env python3
"""Qualify static and memory-home SCmode pair transactions on v205a.

The C cases are derived from the existing v205 storage fixture, with
no additional complex type declaration or arithmetic implementation.
The observer reads the recorded parameter base without touching
simulated state. Combined core read/write cycles remain distinct.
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

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-sc-transactions-v205.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))
VARIANTS=('fixed','parameter','fixed-parameter')


def source(kind):
    t=V['source']()
    param=kind!='fixed'
    fixed=kind!='parameter'
    root='p' if param else 'watch_pair'
    def access(store):
        if not fixed:
            expr=root+'.r.a[i].x'
            return ('result=('+expr+'=x);' if store else 'result='+expr+';')
        lines=['switch(i) {']
        for i in range(4):
            expr=root+'.r.a[%d].x'%i
            lines.append(('case %d: '%i if i<3 else 'default: ')+
                         ('result=('+expr+'=x);' if store else 'result='+expr+';')+' break;')
        return '\n    '.join(lines+['}'])
    a=t.index('static wide NI put_p(');b=t.index('static void insert(',a)
    decl='volatile unsigned long watch_parameter;\n' if param else ''
    functions=[]
    for store in (True,False):
        name='put_p' if store else 'get_p'
        args=('volatile union ps p,' if param else '')+'unsigned i'
        if store:
            args+=',wide x'+(',const unsigned long *want' if param else '')
        lines=['static wide NI '+name+'('+args+')','{']
        if param and store:lines.append('    unsigned j;')
        lines+=['    wide result;']
        if param:lines+=['    watch_parameter=(unsigned long)&p;',
                          '    phase=%d;'%(3 if store else 4)]
        lines+=['    '+access(store)]
        if param:
            lines+=['    phase=0;']
            if store:lines+=['    for(j=0;j<13;++j)if(p.raw[j]!=want[j])fail_id=7;']
        lines+=['    return result;','}','']
        functions+=lines
    t=t[:a]+decl+'\n'.join(functions)+'\n'+t[b:]
    if param:
        edits=(
          ('phase=3;gotp=put_p(selector,p);phase=0;',
           'fail_id=0;gotp=put_p(watch_pair,selector,p,w);\n        if(fail_id)return 1;'),
          ('for(j=0;j<13;++j)if(w[j]!=watch_pair.raw[j])return 1;',
           'for(j=0;j<13;++j)if(watch_pair.raw[j]!=0765432107654UL-j)return 1;\n'
           '        for(j=0;j<13;++j)watch_pair.raw[j]=w[j];'),
          ('phase=4;gotp=get_p(selector);phase=0;', 'gotp=get_p(watch_pair,selector);'),
        )
        for before,after in edits:
            require(t.count(before)==1,'fixture anchor')
            t=t.replace(before,after)
    return t


def observer(w,old):
    # Derive from the already bound v205 generated observer sources.
    # No changes to the CPU core or timing model.
    prior=json.loads((M/'PDP6-GCC-SC-TRANSACTIONS-20261206-V205.json').read_text())['observer']
    for name,key in (('apr-batch-core-v1.c','generated_cpu_sha256'),
                     ('batch-watch-v202.c','adapter_sha256'),
                     ('pdp6-aap-watch-v202','observer_sha256')):
        require(sha(old/name)==prior[key],'old observer artifact')
    for n,h in prior['input_sha256'].items():
        require(sha(ROOT.parent/n)==h,'observer source drift '+n)
    cpu=w/'apr-batch-core-v1.c';cpu.write_bytes((old/cpu.name).read_bytes())
    adapter=(old/'batch-watch-v202.c').read_text()
    edits=(
        ('watch_s, watch_p, watch_marker;', 'watch_s, watch_p, watch_marker, watch_parameter;'),
        ('        if (!(apr->membus.c12 & MEMBUS_MA_FMC_SEL1)',
         '''        unsigned int base = 0;
        if (watch_parameter) {
            word *q = getmemref(&apr->membus, (hword)watch_parameter, 1, NULL);
            if (q) base = (unsigned int)(*q & 0777777);
        }
        if (a == watch_marker && apr->mc_wr)
            fprintf(stderr, "BASE206 %06o\\n", base);
        if (!(apr->membus.c12 & MEMBUS_MA_FMC_SEL1)'''),
        ('|| (a >= watch_p && a < watch_p + 13) || a == watch_marker)) {',
         '|| (a >= watch_p && a < watch_p + 13) || a == watch_marker\n'
         '                || (base >= 020 && a >= base && a < base + 13))) {'),
        ('    debugfp = stderr;',
         '    watch_parameter = strtoul(getenv("WATCH206_P"), NULL, 8);\n'
         '    debugfp = stderr;'),
    )
    for before,after in edits:
        require(adapter.count(before)==1,'observer derivation anchor')
        adapter=adapter.replace(before,after)
    a=w/'batch-watch-v206.c';a.write_text(adapter,encoding='ascii')
    model=hashlib.sha256()
    for path in (cpu,a,*[ROOT.parent/n for n in prior['input_sha256']]):
        model.update(path.read_bytes())
    model_id=model.hexdigest()
    exe=w/'pdp6-aap-watch-v206'
    repo=ROOT.parent;source=repo/'pdp6';tools=repo/'daimos-tools'
    cmd=shlex.split(os.environ.get('CC','cc'))+[
        '-DP10PERF_MODEL_ID="'+model_id+'"','-DP10PERF_INTERLEAVE_ID="'+model_id+'"',
        '-std=c99','-D_DEFAULT_SOURCE','-O2','-Wno-parentheses','-ffunction-sections',
        '-fdata-sections','-I'+str(w),'-I'+str(source/'emu'),'-I'+str(tools),str(a),
        str(source/'emu/mem.c'),str(source/'emu/threading.c'),str(source/'tools/pdp6common.c'),
        '-Wl,--gc-sections','-lpthread','-lm','-o',str(exe)]
    L['run'](cmd,w/'observer-build.log',dict(os.environ))
    return exe,dict(input_sha256=prior['input_sha256'],prior_observer_sha256=prior['observer_sha256'],
                    generated_cpu_sha256=sha(cpu),adapter_sha256=sha(a),model_id=model_id,
                    observer_sha256=sha(exe))


def inspect(path,addr,kind):
    groups=[];current=None;base=None;pending=None
    for line in path.read_text().splitlines():
        if line.startswith('BASE206 '):
            pending=int(line.split()[1],8)
        if not line.startswith('WATCH202 '):continue
        m=re.fullmatch(r'WATCH202 ([0-7]{6}) ([01]) ([01])',line)
        require(m is not None,'malformed watch event')
        a,r,w=int(m[1],8),int(m[2]),int(m[3])
        if a==addr['phase']:
            require(w==1 and pending is not None,'marker write/base')
            if current is None:current=[];base=pending
            else:
                require(base==pending,'base changed inside interval')
                groups.append((base,current));current=None
            pending=None
        elif current is not None:current.append((a,r,w))
    require(current is None and len(groups)==16,'marker interval count')
    result=[]
    for k,(base,events) in enumerate(groups):
        i=k//4;pair=k%4>=2;store=k%2==0
        param=pair and kind!='fixed'
        fixed=pair and kind!='parameter'
        if param:
            require(base>=0o20 and base not in range(addr['watch_pair'],addr['watch_pair']+13),
                    'not a private parameter base')
            root=base
        else:root=addr['watch_pair' if pair else 'watch_scalar']
        # The old observer also logs the previous parameter range
        # during later scalar controls. Only the active object's range
        # belongs to the scalar operation; pair intervals must not
        # touch the original caller object at all.
        if not pair:
            events=[e for e in events if addr['watch_scalar']<=e[0]<addr['watch_scalar']+9]
        elif param:
            require(not any(addr['watch_pair']<=e[0]<addr['watch_pair']+13 for e in events),
                    'accessed caller storage in parameter operation')
        bit=45+(99 if pair else 63)*i
        first=root+bit//36;crossing=bit%36!=0
        words=(2 if pair else 1)+int(crossing)
        want=[]
        for j in range(words):
            a=first+j
            if store:
                partial=crossing and j in (0,words-1)
                if partial and fixed:want.append((a,1,1))
                else:
                    if partial:want.append((a,1,0))
                    want.append((a,0,1))
            else:want.append((a,1,0))
        require(events==want,'request mismatch '+str((kind,k,base,events,want)))
        result.append(dict(base=base,events=events))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','startup-work','old-observer','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    for n,h in prior['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    for n,h in prior['manifests'].items():
        require(sha(M/n)==h,'parent report identity '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin'
    require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 identity')
    for n,h in prior['tools_sha256'].items():require(sha(bin/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir();obs=a.work/'observer';obs.mkdir()
    exe,model=observer(obs,a.old_observer)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    crt,abort=a.work/'crt.dobj',a.work/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
        require(sha(obj)==sha(a.startup_work/obj.name),'startup identity')
    def task(job):
        kind,bits,arch,opt=job
        d=a.work/('%s-%d-%s-%s'%job);d.mkdir()
        f=d/'oracle.c';f.write_text(source(kind),encoding='ascii')
        cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
             '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
             f,'-o',d/'oracle.s']
        L['run'](cmd,d/'compile.log',env)
        L['run']([bin/'das','-F','-C','-O',d/'oracle.dobj',d/'oracle.s'],d/'assemble.log',env)
        objs=[crt,d/'oracle.dobj',abort]
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                  '-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        logs=guest(bin,d,addr,env,(0,0),False)
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],
               WATCH202_M='%o'%addr['phase'],WATCH206_P='%o'%addr.get('watch_parameter',0))
        trace=d/'watch.log'
        L['run']([exe,d/'batch-v196.txt'],trace,e)
        text=trace.read_text()
        require('P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[n]) in text
                for i,n in enumerate(('__test_exit','fail_id'))),'observer guest result')
        groups=inspect(trace,addr,kind)
        print('PASS',d.name,flush=True)
        return dict(kind=kind,bits=bits,arch=arch,opt=opt,input_sha256=sha(f),
                    assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'oracle.dobj'),
                    trace_sha256=sha(trace),groups=groups,**link,**logs)
    jobs=[(kind,b,arch,opt) for kind in VARIANTS for b in (71,72)
          for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-sc-root-transactions-v206',parent_sha256=sha(PARENT),
                cc1_sha256=sha(lib/'cc1'),script_sha256=sha(Path(__file__)),
                observer=model,rows=rows,guest_runs=2*len(rows),observer_runs=len(rows),
                marked_intervals=16*len(rows),sc_intervals=8*len(rows),
                physical_hardware_claim=False,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'profiles;',report['sc_intervals'],'SCmode intervals')


if __name__=='__main__':main()
