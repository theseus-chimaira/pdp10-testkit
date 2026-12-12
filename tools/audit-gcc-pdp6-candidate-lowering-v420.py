#!/usr/bin/env python3
"""Replay the frozen Phase G lowering corpus with installed and rebuilt GCC.

The observer is linked from the exact v382 backend archive after proving
the unmodified link reproduces installed cc1. Compare plain, clean and
instrumented output. A changed historical object is a pending execution
obligation, not a retained result. No pattern classification changes.
"""
import argparse
from collections import Counter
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

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
OLD = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-lowering-reach-v370.py'))
LIB, require, run = (OLD[k] for k in ('LIB', 'require', 'run'))
NORMALIZE = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-lowering-reach-v371.py'))['normalize']
PARENTS = dict(OLD['PARENTS'])
PARENTS.update({
    'PDP6-GCC-PHASE-G-LOWERING-REACH-20261208-V371.json':
        '56a9964e40e528d0c8b318b6f4a18bc8716df7da40717f3e07178317e79d9fce',
    'PDP6-GCC-PHASE-G-LOWERING-RESIDUAL-20261208-V372.json':
        '676b0d918fee9edfedb9ef4eb8243101574b251d8a0903b7a165674f13b429b9',
    'PDP6-GCC-PHASE-G-WIDE-ARITH-CONSTANT-20261208-V384.json':
        '0829f365ab106c2f2963a100cf246814dd5c7cf867e3bc008fb21392e4baaf41',
    'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261208-V389.json':
        'a68d800885255d7333e58a525cb3fcc96b991fa394c9ce9ef6a8ac37c009db49',
})
CLEAN_SHA = '60f1385a6aaf4100355bca700323e06c82937b8d045056fd3550026091b7e21c'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p, digest):
    require(sha(p) == digest, 'identity ' + str(p))
    return json.loads(Path(p).read_text())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'clean', 'work', 'output'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=3)
    a = p.parse_args()
    prefix, clean, w = (x.resolve() for x in (a.prefix, a.clean, a.work))
    w.mkdir()
    parents = {n: load(M/n, h) for n, h in PARENTS.items()}
    def parent(version):
        return next(v for k, v in parents.items() if k.endswith('-V%d.json' % version))
    old, reach, residual, wide, system = map(parent, (364, 371, 372, 384, 389))
    # Independently rebuilt v417 from the complete candidate source.
    base = clean
    candidate = clean
    cand_prefix = candidate/'prefix-v417'
    cand_cc = cand_prefix/LIB/'cc1'
    cand_driver = cand_prefix/'bin/pdp10-dec-none-gcc'
    live_cc = prefix/LIB/'cc1'
    cw, sw, vw = map(Path,(old['work'],system['work'],wide['work']))
    b = base/'build-v417/gcc'
    csha = '10e98a81038651c8564a768a3d7080d9f6ed599df7b5543192dada172f589720'
    def bind():
        for k,h in system['files'].items():
            require(sha(prefix/k)==h,'live file '+k)
            if k not in ('bin/pdp10-dec-none-gcc',str(LIB/'cc1'),str(LIB/'collect2'),str(LIB/'tradcpp0')):
                require(sha(cand_prefix/k)==h,'candidate target file '+k)
        for k,h in system['tool_sha256'].items():
            require(sha(prefix/'bin'/k)==h,'live tool '+k)
            if k!='pdp10-dec-none-gcc':require(sha(cand_prefix/'bin'/k)==h,'candidate tool '+k)
        require(sha(cand_cc)==sha(b/'cc1')==csha,'candidate compiler')
        require(sha(live_cc)==system['compiler_sha256'],'live compiler')
    bind()
    original = load(Path(reach['work'])/'reach-v371.json',reach['reports']['reach-v371.json'])
    prior_groups = {g['code']:g for g in original['groups']}
    require(len(prior_groups)==104,'generator extent')
    obs=w/'observer';obs.mkdir()
    # Use the same wrapper construction as v370, on the newly generated
    # emitter rather than transplanting the older generated code.
    functions={g['function']:g['code'] for g in prior_groups.values()}
    seen=set()
    def wrap(m):
        fn,args,decl=m.groups()
        if fn not in functions:return m.group(0)
        require(fn not in seen,'multiple definitions');seen.add(fn)
        code=functions[fn];body='v420_body_'+str(code)
        types=[]
        for arg in [x.strip() for x in args.split(',') if x.strip()]:
            mm=re.search(r'\brtx\s*(\*?)\s*'+re.escape(arg)+r'\s*(?:ATTRIBUTE_UNUSED)?\s*;',decl)
            require(mm is not None,'argument '+fn+' '+arg)
            types.append('rtx '+mm.group(1))
        proto=', '.join(types) or 'void'
        return ('static rtx '+body+' PARAMS (('+proto+'));\nrtx\n'+fn+' ('+args+')\n'+decl+'{\n  rtx result = '+body+' ('+args+');\n  fprintf (stderr, "LOWER370 '+str(code)+' %d\\n", result != 0);\n  return result;\n}\nstatic rtx\n'+body+' ('+args+')\n'+decl+'{\n')
    src=(b/'insn-emit.c').read_text()
    out=re.sub(r'^rtx\n(gen_\w+) \(([^)\n]*)\)\n((?:[ \t]+[^\n]*\n)*)\{\n',wrap,src,flags=re.M)
    require(seen==set(functions),'missing generators '+str(set(functions)-seen))
    (obs/'insn-emit.c').write_text(out)
    archive=b/'libbackend.a'
    commands=[shlex.split(l) for l in (base/'build.log').read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=next(c for c in commands if '-o' in c and c[c.index('-o')+1]=='cc1')
    plain=list(link);plain[plain.index('-o')+1]=str(obs/'plain-cc1')
    commands=[shlex.split(l) for l in (base/'build.log').read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    compile=next(c for c in commands if '-c' in c and c[-1]=='insn-emit.o')
    compile=[str(obs/'insn-emit.c') if x=='insn-emit.c' else str(obs/'insn-emit.o') if x=='insn-emit.o' else x for x in compile]
    shutil.copyfile(archive,obs/'libbackend.a')
    link[link.index('-o')+1]=str(obs/'cc1')
    link[link.index('libbackend.a')]=str(obs/'libbackend.a')
    with (obs/'build.log').open('wb') as f:
        subprocess.run(plain,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True)
        require(sha(obs/'plain-cc1')==csha,'exact candidate relink')
        for cmd in (compile,['ar','r',str(obs/'libbackend.a'),str(obs/'insn-emit.o')],['ranlib',str(obs/'libbackend.a')],link):
            subprocess.run(cmd,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True)
    (obs/'build-commands.json').write_text(json.dumps([plain,compile,link],indent=2)+'\n')
    print('Exact candidate relink and observer build PASS',sha(obs/'cc1'),flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(cand_prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):
        env.pop(k,None)
    drivers={'system':([cand_driver],env,cand_cc),'observer':([cand_driver,'-B'+str(obs)+'/'],env,obs/'cc1')}
    for key,(cmd,e,cc) in drivers.items():
        selected=Path(subprocess.check_output([*cmd,'-print-prog-name=cc1'],text=True,env=e).strip()).resolve()
        require(selected==cc.resolve(),key+' selector')
    ctx = load(cw/'context-v362.json', old['reports']['context-v362.json'])
    nat, fp = parent(348), parent(226)
    meta = {r['cell']:r for r in load(Path(nat['work'])/'linked.json',
                                     nat['reports']['linked.json'])['rows']}
    fmeta = {r['group']+'/'+r['cell']:r for r in fp['rows']}
    jobs = []
    def flags(bits, arch, opt):
        return ['-march='+arch, '-mlong-long-%dbit'%bits, '-'+opt]
    for x in ctx['rows']:
        domain, n = x['domain'], x['cell']
        d = cw/'context-v362'/domain/n
        if domain == 'natural':
            z = meta[n]
            args = flags(z['bits'], z['arch'], z['opt']) + [
                '-std=c99','-fno-builtin','-fno-common','-ffreestanding',
                '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S']
            jobs.append((domain,n,d/'oracle.c',x['source_sha256'],
                         d/'oracle.s',x['assembly_sha256'],args,True))
        elif domain == 'lowering':
            group, cell = n.split('/')
            srcs = list(d.glob('*.c'))
            require(len(srcs)==1, 'source '+n)
            arch,opt = cell.split('-')[-2:]
            bits = next((int(v) for v in cell.split('-') if v in ('71','72')),71)
            args = flags(bits,arch,opt) + ['-da','-dP','-S']
            if group in ('movement','remaining'):
                args += ['-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common')]
            jobs.append((domain,n,srcs[0],x['source_sha256'],
                         d/'caller-v334.s',x['assembly_sha256'],args,True))
        else:
            z = fmeta[n]
            args = flags(z['bits'],z['arch'],z['opt']) + (
                ['-std=gnu99'] if z['group']=='fold' else ['-std=c99','-mtune=pdp6'])+['-S']
            for y in x['compiled']:
                jobs.append((domain,n+'/'+y['name'],Path(y['source']),y['source_sha256'],
                             d/(Path(y['name']).stem+'.s'),y['assembly_sha256'],args,False))
    res = load(Path(residual['report']), residual['report_sha256'])
    for row in res['rows']:
        n = row['cell']
        bits,arch,opt = n.split('-')
        d = Path(residual['report']).parent/'guests-r4'/n
        src = d/'oracle.c'
        jobs.append(('residual372',n,src,residual['fixture_sha256'],
                     d/'oracle.s',row['assembly_sha256'],
                     flags(int(bits),arch,opt)+['-std=c99','-ffreestanding','-S'],True))
    signed = load(sw/'signed.json', system['reports']['signed.json'])
    for row in signed['rows']:
        if not row['cell'].startswith('residual-'):
            continue
        n = row['cell']
        bits,arch,opt = n.split('-')[1:]
        d = sw/'signed'/n
        jobs.append(('residual373',n,d/'oracle.c',row['source_sha256'],
                     d/'oracle.s',row['assembly_sha256'],
                     flags(int(bits),arch,opt)+['-std=c99','-ffreestanding','-S'],True))
    previous=Path.home()/'tmp/gcc-phase-g-repair-v403.e2gmCESX'
    prev_manifest=load(M/'PDP6-GCC-PHASE-G-ABI-CORPUS-20261208-V408.json','4d4703abd8874ddd879fcf4892afda4348e3ff84a0ac0b851b7258e29d0d2424')
    prev=load(previous/'corpus-v405-r3.json',prev_manifest['reports']['corpus']['sha256'])
    prev_rows={(r['domain'],r['cell']):r for r in prev['rows']}
    jobs=[(domain,n,src,sh,previous/'corpus-v405-r3/audit'/domain/n/'system.s',prev_rows[domain,n]['assembly_sha256']['system'],args,local) for domain,n,src,sh,ref,ah,args,local in jobs]
    require(Counter(j[0] for j in jobs) == {'natural':924,'lowering':130,'floating':300,
                                            'residual372':16,'residual373':16}, 'TU extent')
    # Prioritize the residual witness and arithmetic-related domains.
    order = {'residual373':0,'residual372':1,'lowering':2,'floating':3,'natural':4}
    jobs.sort(key=lambda j:(order[j[0]],j[1]))

    def task(j):
        domain,n,src,sh,ref,ah,args,local = j
        d = w/'audit'/domain/n
        d.mkdir(parents=True)
        row = dict(domain=domain,cell=n,status='FAIL')
        try:
            require(sha(src)==sh and sha(ref)==ah, 'historical source/assembly identity')
            inp = src
            if local:
                (d/src.name).write_bytes(src.read_bytes())
                inp = Path(src.name)
            out = d/('caller-v334.s' if domain=='lowering' else Path(n.split('/')[-1]).stem+'.s' if domain=='floating' else 'oracle.s')
            paths = {}
            for key,(cmd,e,_) in drivers.items():
                run([*cmd,*args,inp,'-o',out.name],d/(key+'.log'),d,e)
                dest = d/(key+'.s')
                out.rename(dest)
                paths[key] = dest
            def assemble(path, label):
                obj = d/(label+'.dobj')
                # Match original natural/residual strict DAS mode and
                # lowering's historical p10run assembler invocation.
                cmd = ([prefix/'bin/das','-B','-F','-C','-o',obj,path]
                       if domain.startswith('residual') or domain=='natural'
                       else [prefix/'bin/pdp10-dec-none-as','-c','-o',obj,path])
                run(cmd,d/(label+'-as.log'),d,env)
                return sha(obj)
            h = {k:sha(f) for k,f in paths.items()}
            same = 'EXACT'
            if len(set(h.values())) != 1:
                require(domain=='lowering' and
                        len({NORMALIZE(f.read_text()) for f in paths.values()})==1,
                        'clean/observer changed executable assembly')
                require(len({assemble(f,k) for k,f in paths.items()})==1,
                        'clean/observer object mismatch')
                same = 'DEBUG_ONLY'
            history = 'EXACT'
            if h['system'] != ah:
                history = ('OBJECT_IDENTICAL' if assemble(paths['system'],'current') ==
                           assemble(ref,'historical') else 'OBJECT_CHANGED')
            counts = Counter()
            for line in (d/'observer.log').read_text().splitlines():
                if line.startswith('LOWER370 '):
                    m = re.fullmatch(r'LOWER370 (\d+) ([01])',line)
                    require(m is not None, 'event syntax')
                    c,v = map(int,m.groups())
                    require(c in prior_groups, 'event code')
                    counts[c,v]+=1
            require(counts, 'no generator events')
            row.update(status='PASS', source_sha256=sh, old_assembly_sha256=ah,
                       assembly_sha256=h, compiler_equivalence=same,
                       historical_equivalence=history, trace_sha256=sha(d/'observer.log'),
                       counts=[[c,v,k] for (c,v),k in sorted(counts.items())],
                       events=sum(counts.values()))
        except Exception as e:
            row.update(error=str(e),traceback=traceback.format_exc())
        return row

    rows = []
    with (w/'progress.jsonl').open('x') as out, ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for row in pool.map(task,jobs):
            rows.append(row)
            out.write(json.dumps(row,sort_keys=True)+'\n')
            out.flush()
            if len(rows)%50==0 or row['status']=='FAIL' or row.get('historical_equivalence')=='OBJECT_CHANGED':
                print(len(rows),row['domain'],row['cell'],row['status'],
                      row.get('historical_equivalence'),row.get('error',''),flush=True)
    bind()
    totals = Counter()
    retained = Counter()
    for r in rows:
        if r['status']=='PASS':
            events = {(c,v):k for c,v,k in r['counts']}
            totals.update(events)
            if r['historical_equivalence']!='OBJECT_CHANGED':
                retained.update(events)
    report = dict(schema='gcc-pdp6-candidate-lowering-v420',parent_sha256=PARENTS,
                  script_sha256=sha(__file__),
                  installed_cc1_sha256=sha(live_cc),candidate_cc1_sha256=sha(cand_cc),
                  observer_sha256=sha(obs/'cc1'),observer_source_sha256=sha(obs/'insn-emit.c'),
                  unmodified_relink_sha256=sha(obs/'plain-cc1'),
                  rows=rows,counts=dict(Counter(r['status'] for r in rows)),
                  historical_counts=dict(Counter(r.get('historical_equivalence','FAIL') for r in rows)),
                  compiler_counts=dict(Counter(r.get('compiler_equivalence','FAIL') for r in rows)),
                  events=sum(totals.values()),
                  observed_nonnull=sorted(c for c in prior_groups if totals[c,1]),
                  identical_witness_nonnull=sorted(c for c in prior_groups if retained[c,1]),
                  remaining=sorted(c for c in prior_groups if not totals[c,1]),
                  classification_changed=False,acceptance_complete=False)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',report['counts'],report['historical_counts'],report['compiler_counts'],
          'observed',len(report['observed_nonnull']),
          'identical witnesses',len(report['identical_witness_nonnull']),
          'remaining',report['remaining'],flush=True)
    require(report['counts']=={'PASS':len(jobs)},'compiler replay failures')


if __name__ == '__main__':
    main()
