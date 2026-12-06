#!/usr/bin/env python3
"""Bind the named-record repair to unchanged MD and current G3 objects.

Historical DAS/linker evidence is retained only with unchanged identities.
Changed compiler objects must have fresh exact-link and guest evidence.
This is not a general all-input lowering or pricing proof.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
I=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-relocation-inventory-v163.py'))
sha,require,O,L=C['sha'],C['require'],C['O'],C['L']
NAMES={
    'md':'PDP6-GCC-MD-INVENTORY-20261205-V142D.json',
    'lowering':'PDP6-GCC-TYPED-WRAP-REBASE-20261205-V142D.json',
    'optimizer':'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json',
    'g3':'PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json',
    'repair':'PDP6-GCC-SCALAR-DOMAIN-REPAIR-20261205-V172A.json',
    'runtime':'PDP6-GCC-RUNTIME-BUILD-REBASE-20261205-V172A.json',
    'g4':'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json',
}
CHANGED='gcc/config/pdp10/pdp10.c'
GCC_CHANGED='pdp10-gcc/'+CHANGED


def inventory_check(old,new,repair):
    require(set(old)==set(new),'inventory keys')
    require({k for k in old if old[k]!=new[k]}=={'cc1_sha256','source_sha256'},
            'unexpected MD/profile drift')
    require(new['cc1_sha256']==repair['cc1_sha256'] and
            old['cc1_sha256']==repair['old_cc1_sha256'],'compiler identity')
    require(set(old['source_sha256'])==set(new['source_sha256']) and
            {k for k in old['source_sha256'] if old['source_sha256'][k]!=new['source_sha256'][k]}=={CHANGED},
            'unexpected compiler source drift')
    require(len(new['definitions'])==568 and len(new['actual_cc1_states'])==64 and
            sum(len(r.get('generated',[])) for r in new['definitions'])==563,
            'inventory count')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','build-gcc','old-source','old-g3-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true',help='validate retained v173 compilation and execution')
    a=p.parse_args()
    root,prefix,build,oldwork,w=(x.resolve() for x in
        (a.git_root,a.prefix,a.build_gcc,a.old_g3_work,a.work))
    paths={k:M/v for k,v in NAMES.items()}
    digests={k:sha(f) for k,f in paths.items()}
    reports={k:json.loads(f.read_text()) for k,f in paths.items()}
    old,parent,g3,repair,runtime,g4=(reports[k] for k in ('md','lowering','g3','repair','runtime','g4'))
    require(parent['refreshed_md_sha256']==digests['md'] and
            repair['archive_rebuild_sha256']==digests['runtime'] and
            repair['parent_sha256']==digests['g4'],'parent identity')
    require(sha(a.old_source)==old['source_sha256'][CHANGED],'old backend identity')
    if not a.audit:
        w.mkdir()
        L['run'](['python3',ROOT/'tools/inventory-gcc-pdp6-md-v122.py',
                 '--gcc-root',root/'pdp10-gcc','--build-gcc',build,
                 '--profile-work',w/'profiles-v173','--output',w/'md-v173.json'],w/'md-v173.log',os.environ)
    new=json.loads((w/'md-v173.json').read_text())
    inventory_check(old,new,repair)
    for k,h in new['source_sha256'].items():require(sha(root/'pdp10-gcc'/k)==h,'MD source '+k)
    sources={}
    for k,h in parent['source_sha256'].items():
        sources['pdp10-gcc/'+k]=new['source_sha256'][k] if k==CHANGED else h
    for report in (g3,repair,runtime,g4):
        for k,h in report['source_sha256'].items():
            require(k not in sources or sources[k]==h,'conflicting source '+k)
            sources[k]=h
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    # Verify the exact repair, rather than treating an arbitrary change
    # to the shared address producer as an equivalent implementation.
    before=a.old_source.read_text()
    after=(root/GCC_CHANGED).read_text()
    old_comment="""  /* The local single-index forms already have specialized lowerings.
     Use this coordinate walk for a scalar array member of an indexed
     ordinary record, including address-taking. */"""
    new_comment="""  /* Local native member arrays use their declared storage coordinates.
     A named record with a dynamic member subscript needs the same
     initial selector as a pointer-derived record.  Keep the existing
     indirect and constant single-index paths outside this change. */"""
    old_guard="""  if ((!TARGET_EXTENDED && !indexed_record)
      || !record || pos < 0 || pos % width"""
    new_guard="""  if ((!TARGET_EXTENDED && !indexed_record
       && (count == NULL_TREE || integer_zerop (count)
           || (TREE_CODE (t) != VAR_DECL && TREE_CODE (t) != PARM_DECL)
           || pdp10_bytesize (TREE_TYPE (t)) != BITS_PER_WORD))
      || !record || pos < 0 || pos % width"""
    require(before.count(old_comment)==before.count(old_guard)==1 and
            before.replace(old_comment,new_comment).replace(old_guard,new_guard)==after,
            'unreviewed backend change')
    generated={}
    for gen,name in (('genemit','insn-emit.c'),('genrecog','insn-recog.c'),
                     ('genoutput','insn-output.c'),('gencodes','insn-codes.h'),
                     ('genpeep','insn-peep.c'),('genopinit','insn-opinit.c')):
        f=build/name
        require(sha(f)==parent['generated'][name] and
                subprocess.check_output([build/gen,'pdp10.md'],cwd=root/'pdp10-gcc/gcc/config/pdp10')==f.read_bytes(),
                'generated drift '+name)
        generated[name]=sha(f)
    require(len(parent['reviewed_lowering_roots'])==104 and
            parent['reviewed_output_paths']==577,'historical lowering domain')
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    selected={k:sha(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name='+k],
                     env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    expected=dict(g3['driver_selection']);expected['cc1']=repair['cc1_sha256']
    require(selected==expected==runtime['driver_selection'] and
            sha(build/'cc1')==selected['cc1'],'driver drift')
    tools=dict(g4['tools_sha256'])
    for k,h in g3['companions'].items():
        if isinstance(h,str):tools[k]=h
    for k,h in tools.items():require(sha(bin/k)==h,'tool drift '+k)
    archives=g4['archive_sha256']
    require(len(archives)==20 and archives==repair['archive_sha256'] and
            archives=={k:r['sha256'] for k,r in runtime['archives'].items()},'archive domain')
    arcs={}
    for k,h in archives.items():
        require(sha(lib/k)==h,'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    objroot=w/'objects-v173';linkroot=w/'changed-links-v173'
    crt=linkroot/'crt.dobj';abort=linkroot/'abort.dobj'
    if not a.audit:
        objroot.mkdir();linkroot.mkdir()
        for f,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
            L['run']([bin/'das','-F','-C','-O',f,src],f.with_suffix('.log'),env)
    def cell(row):
        x=row['configuration'];name='%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt'])
        d=objroot/name;f=d/'candidate.dobj';o=oldwork/'rebase-inputs-v163'/name/'candidate.dobj'
        require(sha(o)==row['sha256']==x['object_sha256'],'historical object drift')
        if not a.audit:
            d.mkdir()
            cmd=[bin/'pdp10-dec-none-gcc','-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
                 *['-I'+str(ROOT/'support'/n) for n in ('gcc','common','include')],
                 '-c',ROOT/'tests/semantic/regression'/x['fixture'],'-o',f]
            with (d/'compile.log').open('wb') as log:
                subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        newrow=I['summarize'](O['words'](f))
        require(newrow['sha256']==sha(f) and newrow['abi']==x['bits'],'current object identity')
        require(newrow['exports']==row['exports'] or
                {(e['name'],e['section']) for e in newrow['exports']}=={(e['name'],e['section']) for e in row['exports']},
                'export drift')
        require(newrow['imports']==row['imports'],'import drift')
        require(set(newrow['forms'])<=set(g3['summaries']['gcc']['forms']),'new relocation form')
        identical=sha(f)==sha(o)
        evidence=None
        if not identical:
            d=linkroot/name
            raw='raw72/' if x['bits']==72 else ''
            libc=raw+'freestanding/libp10c-v2.a'
            key=('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a'
            if not a.audit:
                d.mkdir()
                L['run']([bin/'dlink','--integer-abi=%d'%x['bits'],'-b','1000','-o',d/'guest.dxr',
                          '-M',d/'guest.map',crt,f,abort,lib/libc,lib/key],d/'link.log',env)
            addr,link=C['replay']([crt,f,abort],{k:arcs[k] for k in (libc,key)},d,(),False)
            logs=C['verify_logs'](d,addr,0) if a.audit else C['execute'](bin,d,d/'guest.dxr',addr,env,False)
            evidence=dict(**link,**logs)
        return dict(configuration=x,object=newrow,identical=identical,evidence=evidence)
    with ThreadPoolExecutor(max_workers=8) as pool:rows=list(pool.map(cell,g3['gcc_objects']))
    changed=[r for r in rows if not r['identical']]
    require(len(rows)==72 and len(changed)==12 and
            {r['configuration']['fixture'] for r in changed}=={'pdp10-byte-pointer-torture-v1.c'},'object delta')
    # Negative controls for omission, stale compiler and altered profile.
    negatives={}
    for tag in ('omitted-definition','stale-compiler','changed-profile'):
        bad=copy.deepcopy(new)
        if tag=='omitted-definition':bad['definitions'].pop()
        elif tag=='stale-compiler':bad['cc1_sha256']=old['cc1_sha256']
        else:bad['actual_cc1_states'].pop(next(iter(bad['actual_cc1_states'])))
        try:inventory_check(old,bad,repair)
        except ValueError as exc:negatives[tag]=str(exc)
        else:raise ValueError('accepted '+tag)
    for f in (Path(__file__),ROOT/'tools/inventory-gcc-pdp6-md-v122.py',
              ROOT/'tools/audit-gcc-pdp6-relocation-inventory-v163.py',C['CRT'],ROOT/'support/abort-v1.s',
              *[ROOT/'tests/semantic/regression'/r['configuration']['fixture'] for r in rows]):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-scalar-domain-rebase-v173',parents=digests,
        source_sha256=sources,tools_sha256=tools,driver_selection=selected,
        md_sha256=sha(w/'md-v173.json'),generated=generated,
        md_definitions=568,generated_rows=563,profile_states=64,
        unchanged_output_paths=577,unchanged_lowering_roots=104,
        gcc_objects=rows,gcc_summary=I['aggregate']([r['object'] for r in rows]),
        changed_objects=12,identical_objects=60,guest_runs=24,archive_sha256=archives,
        crt_sha256=sha(crt),abort_sha256=sha(abort),negative_controls=negatives,
        source_complete=False,deployment_ready=False,
        outstanding=['General G2 producer semantics and G5 scalar/store pricing.',
                     'Historical compiler-generated callers outside the bounded G3 corpus are not replayed.'])
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('568 MD definitions; 563 generated rows; 64 profiles; 72 objects (60 identical, 12 replayed); 24 guest results')
    print(report['gcc_summary'])

if __name__=='__main__':main()
