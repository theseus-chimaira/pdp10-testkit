#!/usr/bin/env python3
"""Observe generated lowering calls in a private, source-bound compiler.

Wrap only the 104 existing generator functions. Count returned null and
non-null RTL separately (null is not automatically a failure). Preserve
normal nested generator calls and verify every assembly against v361.
No observed entry implies complete operand or semantic coverage.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-clean-context-v362.py'))
B,LIB,require,run=(V[k] for k in ('B','LIB','require','run'))
PARENTS={
 'PDP6-GCC-PHASE-G-ACCEPTANCE-INDEX-20261208-V369.json':'6619e9e2310ccd4574f358f9495b5bef1b65d1d6815268bf4571d503d3d10dbf',
 'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json':'32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-FLOATING-GRID-20261206-V226.json':'62fe0426dea4aee47ca5ad2c361f6a1c38cc9b6b8e5ad50ad6a315bf503c9862',
}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir()
    def load(p,h):require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
    idx,clean,dep,nat,fp=[load(M/n,h) for n,h in PARENTS.items()];cw=Path(clean['work']);b=cw/'build-v361/gcc';cand=cw/'prefix-v361';cc=cand/LIB/'cc1';gcc=cand/'bin/pdp10-dec-none-gcc';ctx=load(cw/'context-v362.json',clean['reports']['context-v362.json']);meta={x['cell']:x for x in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']};fmeta={x['group']+'/'+x['cell']:x for x in fp['rows']};index=load(Path(idx['work'])/'acceptance-index-v369.json',idx['report_sha256']);ob=[x for x in index['rows'] if x['group']=='lowering'];require(len(ob)==104,'lowering extent')
    def bind():
        for k,h in clean['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(clean['candidate_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in clean['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        for k,h in clean['generated_sha256'].items():require(sha(b/k)==h,'generated '+k)
        require(sha(cc)==sha(b/'cc1')==clean['candidate_cc1_sha256'],'compiler')
    bind();functions={}
    for x in ob:
        kind,name=x['current_id'].split(':',1);code=max(x['current_codes']);fn='gen_'+name if kind=='define_expand' else ('gen_peephole2_' if kind=='define_peephole2' else 'gen_split_')+str(code)
        require(fn not in functions,'duplicate generator');functions[fn]=dict(id=x['id'],definition=x['current_id'],definition_sha256=x['definition_sha256'],code=code,kind=kind)
    require(Counter(x['kind'] for x in functions.values())=={'define_expand':82,'define_peephole2':21,'define_insn_and_split':1},'generator types')
    obs=w/'observer';obs.mkdir();source=(b/'insn-emit.c').read_text();seen=set()
    def wrap(m):
        fn,args,decl=m.groups()
        if fn not in functions:return m.group(0)
        require(fn not in seen,'multiple definitions');seen.add(fn);code=functions[fn]['code'];body='v370_body_'+str(code);argnames=[s.strip() for s in args.split(',') if s.strip()];types=[]
        for arg in argnames:
            match=re.search(r'\brtx\s*(\*?)\s*'+re.escape(arg)+r'\s*(?:ATTRIBUTE_UNUSED)?\s*;',decl);require(match is not None,'argument '+fn+' '+arg);types.append('rtx '+match.group(1))
        prototype=', '.join(types) or 'void'
        return ('/* v370 observation wrapper; original body follows unchanged. */\nstatic rtx '+body+' PARAMS (('+prototype+'));\nrtx\n'+fn+' ('+args+')\n'+decl+'{\n  rtx result = '+body+' ('+args+');\n  fprintf (stderr, "LOWER370 '+str(code)+' %d\\n", result != 0);\n  return result;\n}\nstatic rtx\n'+body+' ('+args+')\n'+decl+'{\n')
    instrumented=re.sub(r'^rtx\n(gen_\w+) \(([^)\n]*)\)\n((?:[ \t]+[^\n]*\n)*)\{\n',wrap,source,flags=re.M);require(seen==set(functions),'missing generators '+str(set(functions)-seen));(obs/'insn-emit.c').write_text(instrumented)
    # Reuse the exact clean-build host command and link inputs; replace only
    # the generated emitter object in a private archive copy.
    log=(cw/'batch.log').read_text().replace('\\\n',' ');cmds=[shlex.split(l) for l in log.splitlines() if l.startswith('cc ')];compile=next(c for c in cmds if '-c' in c and 'insn-emit.c' in c);link=next(c for c in cmds if '-o' in c and c[c.index('-o')+1]=='cc1');compile[compile.index('insn-emit.c')]=str(obs/'insn-emit.c');compile[compile.index('-o')+1]=str(obs/'insn-emit.o');link[link.index('-o')+1]=str(obs/'cc1');link[link.index('libbackend.a')]=str(obs/'libbackend.a');shutil.copyfile(b/'libbackend.a',obs/'libbackend.a')
    with (obs/'build.log').open('wb') as f:
        for cmd in (compile,['ar','r',str(obs/'libbackend.a'),str(obs/'insn-emit.o')],['ranlib',str(obs/'libbackend.a')],link):subprocess.run(cmd,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
    (obs/'build-commands.json').write_text(json.dumps([compile,link],indent=2)+'\n');print('Observer built',sha(obs/'cc1'),flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    driver=[gcc,'-B'+str(obs)+'/'];require(Path(subprocess.check_output([*driver,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(obs/'cc1').resolve(),'observer selection')
    jobs=[]
    def flags(bits,arch,opt):return ['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt]
    for x in ctx['rows']:
        domain,n=x['domain'],x['cell'];d=cw/'context-v362'/domain/n
        if domain=='natural':
            z=meta[n];args=flags(z['bits'],z['arch'],z['opt'])+['-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S'];jobs.append((domain,n,d/'oracle.c',x['source_sha256'],d/'oracle.s',x['assembly_sha256'],args,True))
        elif domain=='lowering':
            group,cell=n.split('/');srcs=list(d.glob('*.c'));require(len(srcs)==1,'lowering source');arch,opt=cell.split('-')[-2:];bits=next((int(v) for v in cell.split('-') if v in ('71','72')),71);args=flags(bits,arch,opt)+['-da','-dP','-S'];args+=['-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common')] if group in ('movement','remaining') else [];jobs.append((domain,n,srcs[0],x['source_sha256'],d/'caller-v334.s',x['assembly_sha256'],args,True))
        else:
            z=fmeta[n];args=flags(z['bits'],z['arch'],z['opt'])+(['-std=gnu99'] if z['group']=='fold' else ['-std=c99','-mtune=pdp6'])+['-S']
            for y in x['compiled']:jobs.append((domain,n+'/'+y['name'],Path(y['source']),y['source_sha256'],d/(Path(y['name']).stem+'.s'),y['assembly_sha256'],args,False))
    require(Counter(j[0] for j in jobs)=={'natural':924,'lowering':130,'floating':300},'TU extent');jobs.sort(key=lambda j:({'lowering':0,'floating':1,'natural':2}[j[0]],j[1]));codes={x['code'] for x in functions.values()}
    def task(j):
        domain,n,src,sh,ref,ah,args,local=j;d=w/'audit'/domain/n;d.mkdir(parents=True);r=dict(domain=domain,cell=n,status='FAIL')
        try:
            require(sha(src)==sh and sha(ref)==ah,'reference identity');inp=src
            if local:inp=d/src.name;inp.write_bytes(src.read_bytes());inp=Path(inp.name)
            out=d/ref.name;cmd=[*driver,*args,inp,'-o',out.name];run(cmd,d/'trace.log',d,env);require(sha(out)==ah,'observer changed assembly');counts=Counter();other=[]
            for line in (d/'trace.log').read_text().splitlines():
                if line.startswith('LOWER370 '):
                    m=re.fullmatch(r'LOWER370 (\d+) ([01])',line);require(m is not None,'malformed event');c,v=map(int,m.groups());require(c in codes,'unknown code');counts[c,v]+=1
                else:other.append(line)
            require(counts,'no lowering events');r.update(status='PASS_OBSERVED',source_sha256=sh,assembly_sha256=ah,trace_sha256=sha(d/'trace.log'),events=sum(counts.values()),counts=[[c,v,n] for (c,v),n in sorted(counts.items())],other_diagnostics=other)
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        return r
    rows=[];total=Counter();state=dict(state='RUNNING',planned=len(jobs),completed=0,passed=0,failed=0,observed_generators=0,pid=os.getpid());B['atomic_json'](w/'status.json',state)
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']=='PASS_OBSERVED':total.update({(c,v):n for c,v,n in r['counts']})
            state.update(completed=len(rows),passed=sum(x['status']=='PASS_OBSERVED' for x in rows),failed=sum(x['status']=='FAIL' for x in rows),observed_generators=len({c for c,v in total}));B['atomic_json'](w/'status.json',state)
            if len(rows)%50==0 or r['status']=='FAIL':print(state,r['cell'],r.get('error',''),flush=True)
    bind();groups=[]
    for fn,x in sorted(functions.items(),key=lambda z:z[1]['code']):
        code=x['code'];groups.append(dict(**x,function=fn,null_returns=total[code,0],nonnull_returns=total[code,1],observed=bool(total[code,0]+total[code,1]),qualification_complete=False))
    result=dict(schema='gcc-pdp6-lowering-reach-v370',parent_sha256=PARENTS,script_sha256=sha(__file__),candidate_cc1_sha256=clean['candidate_cc1_sha256'],observer_sha256=sha(obs/'cc1'),observer_source_sha256=sha(obs/'insn-emit.c'),observer_commands_sha256=sha(obs/'build-commands.json'),rows=rows,groups=groups,events=sum(total.values()),observed_generators=sum(g['observed'] for g in groups),nonnull_generators=sum(g['nonnull_returns']>0 for g in groups),counts=dict(Counter(r['status'] for r in rows)),classification_changed=False,full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if not state['failed'] else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
