#!/usr/bin/env python3
"""Replay volatile and memory-home packed D-format pair accesses."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-PACKED-MIXED-PAIR-FINAL-20261206-V195B.json'
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,sha,require,L=C['O'],C['sha'],C['require'],C['L']
REG=ROOT/'tests/semantic/regression'
TRACE=ROOT/'tools/gcc-pdp6-ac0-trace-v186.gdb.py'
CHANGED='pdp10-gcc/gcc/expr.c'
SOURCE='0890af2bf02f0520ca1a4003c285b88e62927093e98959278dce80902ae630a7'
CC1='4268f3deaff3d51f029dde7b9a1e1ca71cdf585c48ed7491f491cfde72a742be'
NEW=('gcc-pdp6-packed-volatile-pair-v196.c','gcc-pdp6-packed-param-pair-v196.c')
INPUT=M/'PDP6-GCC-PACKED-MIXED-PAIR-REGRESSION-20261206-V195B.json'
PACKED=M/'PDP6-GCC-AC0-PACKED-20261205-V186.json'


def guest(bin,d,addr,env,expected,audit):
    if not audit:
        request=d/'batch-v196.txt'
        request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%
            (d/'guest.dxr','\n'.join('%o'%addr[s] for s in ('__test_exit','fail_id'))))
        L['run']([bin/'pdp6-aap-batch-v1',request],d/'aap.log',env)
        image=d/'guest.simh';script=d/'guest.ini'
        L['run']([bin/'dxrconvert','--simh','-b','1000','--no-go',d/'guest.dxr',image],d/'convert.log',env)
        script.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%image+
            ''.join('echo CHECK %s\nexamine %o\n'%(s,addr[s]) for s in ('__test_exit','fail_id'))+'quit\n')
        L['run']([bin/'pdp6',script],d/'simh.log',env)
    a=d/'aap.log';s=d/'simh.log';al=a.read_text().splitlines();sl=s.read_text()
    require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0])),'AAP stop')
    require('HALT instruction, PC: 000000' in sl,'SIMH stop')
    for i,(name,value) in enumerate(zip(('__test_exit','fail_id'),expected)):
        require(al[i+1]=='P10RUN_WORD_V1 %d %06o %012o'%(i,addr[name],value) and
                re.search(r'^CHECK '+name+r'\s*\n0*%o:\s+%012o\s*$'%(addr[name],value),sl,re.M),
                'guest result '+str(d)+' expected '+str(expected)+' actual '+str(al[:3]))
    return dict(aap_log_sha256=sha(a),simh_log_sha256=sha(s))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','old-prefix','old-source','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    require(sha(a.old_source)==prior['source_sha256'][CHANGED],'old source')
    sources=dict(prior['source_sha256']);sources[CHANGED]=SOURCE
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(gdb)==prior['gdb_sha256'],'GDB drift')
    prefixes={'candidate':prefix,'old':a.old_prefix.resolve()}
    cc1s={};environments={};archives={}
    for version,q in prefixes.items():
        cc1=q/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';cc1s[version]=cc1
        require(sha(cc1)=={'candidate':CC1,'old':prior['driver_selection']['cc1']}[version],
                'compiler identity '+version)
        env=dict(os.environ,PDP10_PREFIX=str(q),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
        for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
        environments[version]=env
        for k,h in prior['tools_sha256'].items():require(sha(q/'bin'/k)==h,'tool drift '+k)
        require(Path(subprocess.check_output([q/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc1.resolve(),'driver selected compiler')
        lib=cc1.parent
        for k,h in prior['archive_sha256'].items():
            require(sha(lib/k)==h,'archive drift '+k)
            if version=='candidate':archives[k]=O['archive'](lib/k)
    crt=w/'crt.dobj';abort=w/'abort.dobj';support=ROOT/'support/abort-v1.s'
    if not a.audit:
        for f,src in ((crt,C['CRT']),(abort,support)):
            L['run']([prefix/'bin/das','-F','-C','-O',f,src],w/(f.stem+'.log'),environments['candidate'])
    require(sha(INPUT)==prior['manifests'][INPUT.name],'parent manifest drift')
    historical=json.loads(INPUT.read_text())
    packed=json.loads(PACKED.read_text())
    keys=lambda r:tuple(r[k] for k in ('bits','arch','opt','fixture'))
    include={keys(r) for r in packed['rows']}
    parents={INPUT.name:sha(INPUT),PACKED.name:sha(PACKED)}
    for filename in ('PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json',
                     'PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        path=M/filename
        include.update(keys(r) for r in json.loads(path.read_text())['rows'])
        parents[filename]=sha(path)
    jobs={keys(r):(r,keys(r) in include) for r in historical['rows']
          if r['version']=='candidate'}
    require(len(jobs)==540 and len(include)==148,'historical domain')
    for bits in (71,72):
        for arch in ('base','pdp6'):
            for opt in ('O0','O1','O2','Os'):
                for name in NEW:jobs[bits,arch,opt,name]=(None,False)
    tasks=[('candidate',k,r,inc,(0,0)) for k,(r,inc) in sorted(jobs.items())]
    # Retain both independent old failures across three optimization levels.
    tasks += [('old',(71,'pdp6',opt,name),None,False,(1,marker))
              for opt in ('O0','O2','Os')
              for name,marker in ((NEW[0],3),(NEW[1],2))]
    def task(task):
        version,key,priorrow,inc,expected=task
        bits,arch,opt,name=key
        q=prefixes[version];bin=q/'bin';lib=cc1s[version].parent;env=environments[version]
        raw='raw72/' if bits==72 else ''
        libc=raw+'freestanding/libp10c-v2.a'
        libgcc=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        d=w/('%s-%d-%s-%s-%s'%(version,bits,arch,opt,Path(name).stem))
        src=REG/name;f=d/'oracle.c';o=d/'oracle.dobj';asm=d/'oracle.s'
        source=src.read_text()
        if 'fail_id' not in source:source+='\nint fail_id;\n'
        if not a.audit:
            d.mkdir();f.write_text(source,encoding='ascii')
            args=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,
                '-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding',
                '-I',ROOT/'support/gcc','-I',ROOT/'support/common']
            if inc:args+=['-I',ROOT/'support/include']
            args+=['-da','-S',f.name,'-o',asm.name]
            with (d/'compile.log').open('wb') as log:
                subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=log,
                               stderr=subprocess.STDOUT,check=True,timeout=60)
            # Trace only new fixtures and negative controls. Historical
            # callers get a fresh ordinary compile/link/run.
            if priorrow is None:
                (d/'untraced.s').write_bytes(asm.read_bytes())
                driver=subprocess.run(list(map(str,[args[0],'-###',*args[1:]])),
                    cwd=d,env=env,capture_output=True,text=True,check=True)
                cmds=[shlex.split(line) for line in driver.stderr.splitlines() if line.lstrip().startswith('"')]
                cmds=[cmd for cmd in cmds if Path(cmd[0]).name=='cc1']
                require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc1s[version].resolve(),'driver trace')
                (d/'command.json').write_text(json.dumps(cmds[0],indent=2)+'\n')
                with (d/'trace.log').open('wb') as log:
                    subprocess.run([gdb,'-nx','-batch','-ex','set pagination off',
                        '-ex','set confirm off','-ex','source '+str(TRACE),
                        '-ex','run '+shlex.join(cmds[0][1:]),cc1s[version]],
                        cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
            L['run']([bin/'das','-F','-C','-O',o,asm],d/'assemble.log',env)
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                '-M',d/'guest.map',crt,o,abort,lib/libc,lib/libgcc],d/'link.log',env)
        require(f.read_text()==source,'oracle drift')
        trace=[]
        if priorrow is None:
            require(sha(asm)==sha(d/'untraced.s'),'tracing changed output')
            txt=(d/'trace.log').read_text()
            trace=[json.loads(line[6:]) for line in txt.splitlines() if line.startswith('TRACE ')]
            done=re.findall(r'^TRACE_DONE (\d+) 0$',txt,re.M)
            require('TRACE_ERROR' not in txt and len(done)==1 and
                    int(done[0])==sum(t[-1] for t in trace),'trace completion')
        addr,link=C['replay']([crt,o,abort],{k:archives[k] for k in (libc,libgcc)},d,(),False)
        logs=guest(bin,d,addr,env,expected,a.audit)
        dumps=list(d.glob('*.mach'));require(len(dumps)==1,'final RTL')
        data=dict(version=version,bits=bits,arch=arch,opt=opt,fixture=name,
            expected=list(expected),input_sha256=sha(f),assembly_sha256=sha(asm),
            object_sha256=sha(o),rtl_sha256=sha(dumps[0]),trace_rows=trace,**link,**logs)
        if priorrow:
            require(sha(f)==priorrow['input_sha256'],'historical source drift')
            data['assembly_identical']=sha(asm)==priorrow['assembly_sha256']
        else:
            data['trace_log_sha256']=sha(d/'trace.log')
            split=sum(t[-1] for t in trace if t[0]=='pdp10_output_movsi')
            scratch=sum(t[-1] for t in trace if t[0]=='pdp10_output_movsi'
                        and t[2]==1 and t[7]=='REG:0')
            data.update(split_calls=split,split_ac0_stores=scratch)
        if version=='candidate' and priorrow is None:
            require(split==scratch==0,'late split helper '+d.name)
            require(not any(t[11] or t[12] for t in trace),
                    'unexpected reconstructed field '+d.name)
        # Verify static final RTL references, not bus transaction counts.
        if version=='candidate' and priorrow is None and opt=='O2':
            counts=({'put':8,'get':4,'indirect':8} if name==NEW[0]
                    else {'plain':0,'qualified':12})
            checks={}
            rtl=dumps[0].read_text()
            for fn,want in counts.items():
                body=re.search(r'^;; Function '+fn+r'(?:\s|$).*?(?=^;; Function |\Z)',
                               rtl,re.M|re.S)
                require(body is not None,'missing function '+fn)
                got=len(re.findall(r'\(mem/v:SI ',body[0]))
                require(got==want,'volatile RTL drift '+str((d,fn,got,want)))
                checks[fn]=got
            data['volatile_rtl_checks']=checks
        print('PASS',d.name,expected,flush=True)
        return data
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,tasks))
    for f in (Path(__file__),TRACE,support,*[REG/n for n in NEW]):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-packed-volatile-pair-v196a',parent_sha256=sha(PARENT),
        input_manifests=parents,source_sha256=sources,tools_sha256=prior['tools_sha256'],
        cc1_sha256=CC1,old_cc1_sha256=sha(cc1s['old']),
        gdb_sha256=sha(gdb),rows=rows,links=len(rows),guest_runs=2*len(rows),
        historical_assemblies_identical=sum(r.get('assembly_identical',False) for r in rows),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'links;',2*len(rows),'guest runs;',
          report['historical_assemblies_identical'],'historical assembly identities')
if __name__=='__main__':main()
