#!/usr/bin/env python3
"""Exercise the actual two-result optab through normal guest compilation.

The test-only generic dispatch selects the registered 534 generator,
then leaves ordinary optimization, register allocation and final output
intact. Compile a normal control too, with independently computed values.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('clean','work','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args()
    b,w=(x.resolve() for x in (a.clean,a.work));w.mkdir()
    prefix=b/'prefix-v489';cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    csha=sha(cc)
    assert csha==sha(b/'build-v489/gcc/cc1')
    build=b/'build-v489/gcc'
    frag=ROOT/'support/gcc/phase-g-divmod-dispatch-v419.inc'
    s=(b/'source-v489/gcc/expmed.c').read_text()
    i=s.index('  static HOST_WIDE_INT last_div_const = 0;',s.index('expand_divmod (rem_flag'))
    end=s.index('\n',i)
    src=w/'expmed.c';src.write_text(s[:end]+'\n'+frag.read_text()+s[end:])
    # Instrument just generator 534 in the freshly generated emitter.
    emitter=(build/'insn-emit.c').read_text()
    m=re.search(r'^rtx\n(gen_udivmodsi4) \(([^)\n]*)\)\n((?:[ \t]+[^\n]*\n)*)\{\n',emitter,re.M)
    assert m
    fn,args,decl=m.groups()
    types=['rtx' for x in args.split(',')]
    body='v418_body_534'
    wrapper=('static rtx '+body+' PARAMS (('+', '.join(types)+'));\nrtx\n'+fn+' ('+args+')\n'+decl+'{\n  rtx result = '+body+' ('+args+');\n  fprintf (stderr, "LOWER370 534 %d\\n", result != 0);\n  return result;\n}\nstatic rtx\n'+body+' ('+args+')\n'+decl+'{\n')
    em=w/'insn-emit.c';em.write_text(emitter[:m.start()]+wrapper+emitter[m.end():])
    archive=build/'libbackend.a';lib=w/'libbackend.a';shutil.copyfile(archive,lib)
    cmds=[shlex.split(l) for l in (b/x27build-v489.logx27).read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=next(c for c in cmds if '-o' in c and c[c.index('-o')+1]=='cc1')
    plain=list(link);plain[plain.index('-o')+1]=str(w/'plain-cc1')
    link[link.index('-o')+1]=str(w/'cc1')
    link[link.index('libbackend.a')]=str(lib)
    compile=next(x for x in cmds if '-c' in x and x[-1]=='expmed.o')
    obj=w/'expmed.o'
    compile=[str(src) if x.endswith('/expmed.c') else str(obj) if x=='expmed.o' else x for x in compile]
    ec=next(x for x in cmds if '-c' in x and x[-1]=='insn-emit.o')
    eo=w/'insn-emit.o'
    ec=[str(em) if x=='insn-emit.c' else str(eo) if x=='insn-emit.o' else x for x in ec]
    commands=[plain,compile,ec,['ar','r',str(lib),str(obj),str(eo)],['ranlib',str(lib)],link]
    with (w/'build.log').open('wb') as f:
        for i,cmd in enumerate(commands):
            subprocess.run(cmd,cwd=build,stdout=f,stderr=subprocess.STDOUT,check=True)
            if i==0:assert sha(w/'plain-cc1')==csha
    (w/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','PDP10_PHASE_G_DIVMOD_V418'):
        env.pop(k,None)
    driver=prefix/'bin/pdp10-dec-none-gcc'
    fixture=ROOT/'tests/semantic/regression/gcc-pdp6-udivmod-optab-v416.c'
    numerators=[0,1,2,3,(1<<18)-1,1<<18,(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-2,(1<<36)-1]
    denominators=[1,2,3,(1<<18)-1,1<<18,int('1000003',8),(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-1]
    vectors=list(itertools.product(numerators,denominators))
    header=''.join('    {'+','.join('0%oU'%x for x in (n,d,n//d,n%d))+'},\n' for n,d in vectors)
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(job):
        cpu,bits,opt=job;d=w/('%s-%d-%s'%job);d.mkdir()
        (d/'divmod-v416-vectors.h').write_text(header)
        src=d/'oracle.c';src.write_bytes(fixture.read_bytes())
        flags=['-march='+cpu,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding','-I'+str(d),'-S',src.name]
        row=dict(cpu=cpu,bits=bits,opt=opt,status='FAIL',models={})
        try:
            def compile_with(cmd,e,name):
                with (d/(name+'.log')).open('wb') as f:
                    subprocess.run([*cmd,*flags,'-o',name+'.s'],cwd=d,env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
                return d/(name+'.s')
            normal=compile_with([driver],env,'normal')
            control=compile_with([driver,'-B'+str(w)+'/'],env,'control')
            assert sha(normal)==sha(control)
            forced=compile_with([driver,'-B'+str(w)+'/'],dict(env,PDP10_PHASE_G_DIVMOD_V418='1'),'forced')
            count=len(re.findall(r'^LOWER370 534 1$',(d/'forced.log').read_text(),re.M))
            assert count>=2,count
            guards=re.findall(r'^GUARD418 (\d+) ([01]) (-?\d+)$',(d/'forced.log').read_text(),re.M)
            assert len(guards)==10,guards
            row['guards']=guards
            row.update(nonnull_534=count,normal_sha256=sha(normal),forced_sha256=sha(forced))
            for variant,asm in [('normal',normal),('forced',forced)]:
                for model in ('aap','simh'):
                    out=d/(variant+'-'+model)
                    cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',out,'--name','divmod-v418','--expect','__test_exit=0','--expect','fail_id=0','--gcc-extra',flags[0],'--gcc-extra',flags[1],support[0],asm,*support[1:]]
                    proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
                    log=d/(variant+'-'+model+'.log');log.write_text(proc.stdout)
                    rep=out/'divmod-v418.report.txt'
                    row['models'][variant+'-'+model]=dict(status='PASS' if proc.returncode==0 and rep.exists() and 'result=PASS' in rep.read_text() else 'FAIL',log_sha256=sha(log),report_sha256=sha(rep) if rep.exists() else None,diagnostic=proc.stdout)
            if all(x['status']=='PASS' for x in row['models'].values()):row['status']='PASS'
        except Exception as e:row['error']=str(e)
        print(job,row['status'],row.get('nonnull_534'),row.get('error',''),flush=True)
        return row
    jobs=list(itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,jobs))
    report=dict(schema='gcc-pdp6-udivmod-optab-v516',compiler_sha256=csha,observer_sha256=sha(w/'cc1'),script_sha256=sha(__file__),fixture_sha256=sha(fixture),dispatch_sha256=sha(frag),vectors=len(vectors),vector_sha256=hashlib.sha256(header.encode('ascii')).hexdigest(),rows=rows)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    assert all(r['status']=='PASS' for r in rows)
if __name__=='__main__':main()
