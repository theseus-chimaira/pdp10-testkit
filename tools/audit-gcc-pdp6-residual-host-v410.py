#!/usr/bin/env python3
"""Exercise residual generated matcher windows and optab/split dispatch.

Use a separately linked observer, with synthetic RTL windows and explicit
live-out sets. Do not equate these witnesses with naturally emitted C RTL
or with guest execution. Verify the untouched C function's assembly.
DFSC is a natural KI10 compile-only positive and pre-KI10 negative.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CODES = {496,497,503,534,560,597,598,599,601,602,604,612,617,619,620,623}
PEEPS = CODES - {503,534,560}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('build','source','prefix','build-log','candidate','work','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    a = ap.parse_args()
    b,s,p,w = (x.resolve() for x in (a.build,a.source,a.prefix,a.work))
    w.mkdir()
    cc = p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    candidate=a.candidate.resolve()
    if sha(cc)!=sha(candidate/'cc1'):
        raise ValueError('prefix does not match candidate')
    srcs = {}
    for name,fragment,func,marker in (
        ('recog','probe','v399_probe_peepholes','  /* Initialize the regsets we\'re going to use.  */'),
        ('toplev','expand','v399_probe_expanders','  timevar_push (TV_REST_OF_COMPILATION);')):
        src = (s/(name+'.c')).read_text()
        frag = ROOT/'support/gcc'/('phase-g-residual-'+fragment+('-v410.inc' if fragment=='probe' else '-v399.inc'))
        at = src.index('/* Perform the peephole2 optimization pass.  */' if name=='recog' else '\nvoid\nrest_of_compilation (decl)')
        src = src[:at]+frag.read_text()+'\n'+src[at:]
        call = '  if (getenv ("PDP10_PHASE_G_PROBE_V399"))\n    '+func+' ();\n'
        src = src.replace(marker,call+marker if name=='recog' else marker+'\n'+call,1)
        srcs[name] = w/(name+'.c')
        srcs[name].write_text(src)
    # The generated functions remain unchanged except for an observer
    # wrapper. This checks actual invocation, not merely a match result.
    functions = {'gen_peephole2_%d'%n:n for n in PEEPS}
    functions.update(gen_split_503=503,gen_udivmodsi4=534,gen_DFSC=560)
    seen=set()
    def wrap(m):
        fn,args,decl=m.groups()
        if fn not in functions:
            return m.group(0)
        code=functions[fn]
        if code in seen:
            raise ValueError('duplicate generator')
        seen.add(code)
        body='v399_body_'+str(code)
        names=[x.strip() for x in args.split(',') if x.strip()]
        types=[]
        for arg in names:
            mm=re.search(r'\brtx\s*(\*?)\s*'+re.escape(arg)+r'\s*(?:ATTRIBUTE_UNUSED)?\s*;',decl)
            if not mm:
                raise ValueError('generator argument '+fn)
            types.append('rtx '+mm.group(1))
        proto=', '.join(types) or 'void'
        return ('static rtx '+body+' PARAMS (('+proto+'));\nrtx\n'+fn+' ('+args+')\n'+decl+'{\n  rtx result = '+body+' ('+args+');\n  fprintf (stderr, "LOWER399 '+str(code)+' %d\\n", result != 0);\n  return result;\n}\nstatic rtx\n'+body+' ('+args+')\n'+decl+'{\n')
    src=(b/'insn-emit.c').read_text()
    instrumented=re.sub(r'^rtx\n(gen_\w+) \(([^)\n]*)\)\n((?:[ \t]+[^\n]*\n)*)\{\n',wrap,src,flags=re.M)
    if seen!=CODES:
        raise ValueError('missing generator definitions '+str(CODES-seen))
    srcs['insn-emit']=w/'insn-emit.c'
    srcs['insn-emit'].write_text(instrumented)
    cmds=[shlex.split(l) for l in a.build_log.read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=shlex.split((candidate/'commands.txt').read_text().splitlines()[-1])
    plain=list(link);plain[plain.index('-o')+1]=str(w/'plain-cc1')
    shutil.copyfile(candidate/'libbackend.a',w/'libbackend.a')
    link[link.index('-o')+1]=str(w/'cc1')
    link[link.index(str(candidate/'libbackend.a'))]=str(w/'libbackend.a')
    commands=[]
    for name,f in srcs.items():
        cmd=next(c for c in cmds if '-c' in c and c[-1]==name+'.o')
        cmd=[str(f) if x==name+'.c' or x.endswith('/'+name+'.c') else str(w/(name+'.o')) if x==name+'.o' else x for x in cmd]
        commands.append(cmd)
        if name+'.o' in link:
            link[link.index(name+'.o')]=str(w/(name+'.o'))
        else:
            commands.append(['ar','r',str(w/'libbackend.a'),str(w/(name+'.o'))])
    commands.extend([['ranlib',str(w/'libbackend.a')],link])
    with (w/'build.log').open('wb') as f:
        subprocess.run(plain,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True)
        assert sha(w/'plain-cc1')==sha(cc)
        for cmd in commands:
            subprocess.run(cmd,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True)
    (w/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    env.pop('PDP10_PHASE_G_PROBE_V399',None)
    gcc=p/'bin/pdp10-dec-none-gcc'
    fixture=ROOT/'tests/semantic/regression/gcc-pdp6-residual-host-v397.c'
    dfsc=ROOT/'tests/semantic/regression/gcc-pdp6-dfsc-guard-v399.c'
    rows=[]
    for cpu in ('base','166'):
        for bits in (71,72):
            d=w/('%s-%d'%(cpu,bits))
            d.mkdir()
            flags=['-march='+cpu,'-mlong-long-%dbit'%bits,'-std=c99','-O2','-S',str(fixture)]
            subprocess.run([gcc,*flags,'-o',d/'plain.s'],cwd=d,env=env,check=True)
            with (d/'trace.log').open('wb') as f:
                subprocess.run([gcc,'-B'+str(w)+'/',*flags,'-o',d/'probe.s'],cwd=d,env=dict(env,PDP10_PHASE_G_PROBE_V399='1'),stdout=f,stderr=subprocess.STDOUT,check=True)
            if sha(d/'plain.s')!=sha(d/'probe.s'):
                raise ValueError('probe changed guest assembly')
            trace=(d/'trace.log').read_text()
            windows=[]
            for m in re.finditer(r'PROBE399 BEGIN (\d+) (\d+)\n(.*?)PROBE399 END \1 \2 (\d+) (-?\d+)\n(.*?)(?=PROBE399 (?:INPUT|BEGIN)|\Z)',trace,re.S):
                code,neg=int(m[1]),int(m[2])
                output=[list(map(int,x)) for x in re.findall(r'PROBE399 OUTPUT (\d+) (\d+) (-?\d+) (\d+)',m[6])]
                invoked=bool(re.search(r'^LOWER399 '+str(code)+r' 1$',m[3],re.M))
                windows.append(dict(code=code,negative=neg,invoked=invoked,match=int(m[4]),length=int(m[5]),outputs=output))
            inputs=[list(map(int,x)) for x in re.findall(r'PROBE399 INPUT (\d+) (\d+) (\d+) (-?\d+) (\d+)',trace)]
            rows.append(dict(cpu=cpu,bits=bits,windows=windows,inputs=inputs,
                             split_correct='PROBE399 SPLIT_OFFSET 1' in trace,
                             trace_sha256=sha(d/'trace.log'),assembly_sha256=sha(d/'plain.s')))
    guards=[]
    for cpu in ('base','pdp6','ki10'):
        for bits in (71,72):
            d=w/('dfsc-%s-%d'%(cpu,bits))
            d.mkdir()
            flags=['-march='+cpu,'-mlong-long-%dbit'%bits,'-std=gnu99','-O2','-S',str(dfsc),'-o',d/'probe.s']
            proc=subprocess.run([gcc,'-B'+str(w)+'/',*flags],cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            (d/'trace.log').write_text(proc.stdout)
            guards.append(dict(cpu=cpu,bits=bits,returncode=proc.returncode,
                reached='LOWER399 560 1' in proc.stdout,
                rejected='requires KI10 or later' in proc.stdout,trace_sha256=sha(d/'trace.log')))
    report=dict(schema='gcc-pdp6-residual-host-v410',compiler_sha256=sha(cc),
                observer_sha256=sha(w/'cc1'),script_sha256=sha(__file__),
                rows=rows,dfsc=guards,guest_execution=False,acceptance_complete=False)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    for row in rows:
        positive={x['code'] for x in row['windows'] if not x['negative'] and x['invoked']}
        negative={x['code'] for x in row['windows'] if x['negative'] and x['invoked']}
        invalid=[x for x in row['inputs'] if not x[1] and (x[3]<0 or not x[4])]
        outputs=[x for win in row['windows'] if win['invoked'] for x in win['outputs'] if x[2]<0 or not x[3]]
        print(row['cpu'],row['bits'],'positive',sorted(positive),'negative',sorted(negative),'invalid inputs',invalid,'invalid outputs',outputs,'split',row['split_correct'])
    print('DFSC',guards)
    for row in rows:
        wanted = CODES - {560}
        if row['cpu']=='base':
            wanted -= {612}
        positive = {x['code'] for x in row['windows'] if not x['negative'] and x['invoked']}
        negative = {x['code'] for x in row['windows'] if x['negative'] and x['invoked']}
        assert positive==wanted, (row['cpu'],row['bits'],positive,wanted)
        assert not negative, negative
        assert row['split_correct']
        assert all(x[3]>=0 and x[4] for x in row['inputs'] if not x[1]), row['inputs']
        assert all(x[2]>=0 and x[3] for win in row['windows'] if win['invoked'] for x in win['outputs'])
    assert all(g['returncode']==0 and g['reached'] and not g['rejected'] if g['cpu']=='ki10'
               else g['returncode']!=0 and not g['reached'] and g['rejected'] for g in guards)
    print('PASS: all applicable residual generator windows, outputs and negative controls')

if __name__=='__main__':
    main()
