#!/usr/bin/env python3
"""Qualify word-addressed packed union roots with actual emitter traces."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,sha,require,L=C['O'],C['sha'],C['require'],C['L']
PARENT=ROOT/'manifests/PDP6-GCC-PACKED-INDIRECT-ROOT-FINAL-20261205-V191A.json'
REG=ROOT/'tests/semantic/regression'
CASES=('gcc-pdp6-packed-union-root-v192.c',
       'gcc-pdp6-packed-union-width-v192.c')
TRACE=ROOT/'tools/gcc-pdp6-ac0-trace-v186.gdb.py'
CRT=C['CRT']

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    arcs={}
    for k,h in prior['archive_sha256'].items():
        require(sha(lib/k)==h,'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==prior['driver_selection']['cc1'],'candidate compiler identity')
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(gdb)==prior['gdb_sha256'],'GDB drift')
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc1.resolve(),'driver selected compiler')
    crt=w/'crt.dobj';abort=w/'abort.dobj';support=ROOT/'support/abort-v1.s'
    if not a.audit:
        for f,src in ((crt,CRT),(abort,support)):
            L['run']([bin/'das','-F','-C','-O',f,src],w/(f.stem+'.log'),env)
    jobs=[(bits,arch,opt,name) for bits in (71,72) for arch in ('base','pdp6')
          for name in CASES for opt in (
          ('O0','O1','O2','Os'))]
    def task(job):
        bits,arch,opt,name=job
        raw='raw72/' if bits==72 else ''
        libc=raw+'freestanding/libp10c-v2.a'
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        d=w/('%d-%s-%s-%s'%(bits,arch,opt,Path(name).stem))
        src=REG/name
        f=d/'oracle.c';o=d/'oracle.dobj';asm=d/'oracle.s'
        source=src.read_text()
        if 'fail_id' not in source:source+='\nint fail_id;\n'
        if not a.audit:
            d.mkdir();f.write_text(source,encoding='ascii')
            args=[bin/'pdp10-dec-none-gcc','-march='+arch,
                  '-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin',
                  '-fno-common','-ffreestanding','-I',ROOT/'support/gcc',
                  '-I',ROOT/'support/common','-I',ROOT/'support/include',
                  '-da','-S',f.name,'-o',asm.name]
            # First build normally, then compare the real traced output.
            with (d/'compile.log').open('wb') as log:
                subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=log,
                               stderr=subprocess.STDOUT,check=True,timeout=60)
            (d/'untraced.s').write_bytes(asm.read_bytes())
            driver=subprocess.run(list(map(str,[args[0],'-###',*args[1:]])),
                cwd=d,env=env,capture_output=True,text=True,check=True)
            cmds=[shlex.split(line) for line in driver.stderr.splitlines()
                  if line.lstrip().startswith('"')]
            cmds=[cmd for cmd in cmds if Path(cmd[0]).name=='cc1']
            require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc1.resolve(),'driver command')
            (d/'command.json').write_text(json.dumps(cmds[0],indent=2)+'\n')
            with (d/'trace.log').open('wb') as log:
                subprocess.run([gdb,'-nx','-batch','-ex','set pagination off',
                   '-ex','set confirm off','-ex','source '+str(TRACE),
                   '-ex','run '+shlex.join(cmds[0][1:]),cc1],cwd=d,env=env,
                   stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
            L['run']([bin/'das','-F','-C','-O',o,asm],d/'assemble.log',env)
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',crt,o,abort,lib/libc,lib/key],d/'link.log',env)
        require(sha(asm)==sha(d/'untraced.s'),'tracing changed assembly')
        txt=(d/'trace.log').read_text()
        traces=[json.loads(line[6:]) for line in txt.splitlines() if line.startswith('TRACE ')]
        done=re.findall(r'^TRACE_DONE (\d+) 0$',txt,re.M)
        require('TRACE_ERROR' not in txt and len(done)==1 and
                int(done[0])==sum(t[-1] for t in traces),'trace completion')
        require(f.read_text()==source,'oracle drift')
        addr,link=C['replay']([crt,o,abort],{k:arcs[k] for k in (libc,key)},d,(),False)
        logs=C['verify_logs'](d,addr,0) if a.audit else C['execute'](bin,d,d/'guest.dxr',addr,env,False)
        # Bind final RTL and emitted instructions, retaining the actual
        # storage metadata instead of inferring it from a C declaration.
        dumps=list(d.glob('*.mach'))
        require(len(dumps)==1,'missing final RTL')
        rtl=dumps[0].read_text()
        modes={m:len(re.findall(r'\(mem(?:/[a-z]+)?:'+m+r'\b',rtl)) for m in ('QI','HI','SI')}
        opcodes={}
        for op in ('movem','hrrm','hrlm','hrrzm','dpb','idpb','ldb','ildb','hrrz','hrre','move','andi'):
            opcodes[op]=len(re.findall(r'^\s*'+op+r'\s',asm.read_text(),re.M|re.I))
        # Verify the actual field selectors and register/home boundary
        # in O2, where the one-word nonvolatile parameter stays in AC1.
        checks={}
        if name==CASES[1] and opt=='O2':
            expected={
                'put_1':['dpb 4,[POINT 27,(1),35]', 'dpb 2,[POINT 9,1(1),8]'],
                'put_2':['hrrm 4,(1)', 'hrlm 2,1(1)'],
                'put_3':['dpb 4,[POINT 9,(1),35]', 'dpb 2,[POINT 27,1(1),26]'],
                'tiny':['dpb 2,[POINT 9,1,17]'],
                'tinyv':['movem 1,(017)', 'dpb 2,[POINT 9,(017),17]']}
            for fn,want in expected.items():
                body=re.search(r'^'+fn+r':\n(.*?)(?=^\w+:|\Z)',asm.read_text(),re.M|re.S)
                require(body is not None,'missing function '+fn)
                got=[l.strip() for l in body[1].splitlines()
                     if re.match(r'^\s*(dpb|hrrm|hrlm|movem)\s',l)]
                require(got==want,'field output drift '+str((d,fn,got)))
                checks[fn]=got
        require(not any(t[10] or t[11] or t[12] or t[0]=='pdp10_output_movsi'
                        or (t[2] and t[7]=='REG:0') for t in traces),
                'unexpected nested or scratch store '+d.name)
        print('PASS',d.name,flush=True)
        return dict(bits=bits,arch=arch,opt=opt,fixture=name,input_sha256=sha(f),
            object_sha256=sha(o),assembly_sha256=sha(asm),rtl_sha256=sha(dumps[0]),
            memory_modes=modes,opcodes=opcodes,trace_rows=traces,
            selector_checks=checks,
            command_sha256=sha(d/'command.json'),trace_log_sha256=sha(d/'trace.log'),**link,**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,jobs))
    sources=dict(prior['source_sha256'])
    for f in (Path(__file__),TRACE,support,*[REG/n for n in CASES]):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    require(len(rows)==32,'union qualification domain')
    require(all(t[13]==1 for r in rows for t in r['trace_rows']),
            'non-final emitter call')
    report=dict(schema='gcc-pdp6-packed-union-v192',parent_sha256=sha(PARENT),
        cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),
        source_sha256=sources,tools_sha256=prior['tools_sha256'],rows=rows,
        links=len(rows),guest_runs=2*len(rows),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'links;',2*len(rows),'guest runs')

if __name__=='__main__':main()
