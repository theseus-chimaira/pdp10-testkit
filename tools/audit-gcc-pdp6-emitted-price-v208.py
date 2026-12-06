#!/usr/bin/env python3
"""Join actual emitted instruction words to isolated timing evidence.

Assembler provenance distinguishes code, literals, inline data and
padding. Replay the current linked images, not arbitrary opcode-shaped
words. Context-dependent forms are not promoted to exact costs.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-words-v165.py'))
O,sha,require=V['O'],V['sha'],V['require']
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
P=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v1.py'))
H=0o777777
MAIN='PDP6-GCC-PACKED-PRICE-REGRESSION-20261206-V205A.json'
RUNTIME='PDP6-GCC-RUNTIME-WORDS-20261205-V165.json'
ORIGINS={
 'v196a':'gcc-task-g5-volatile-pair-v196.RCR84OqQ/semantic-v196a',
 'v198b':'gcc-packed-pair-v198.FRBL3kd1/semantic-v198b',
 'v198b-extra':'gcc-packed-pair-v198.FRBL3kd1/existing-pairs-v198b',
 'v199b':'gcc-packed-di-v199.XueslEgu/semantic-v199b',
 'v202a':'gcc-packed-scalar-v202.KLHQL5us/semantic-v202a',
 'v203a':'gcc-packed-width-v203.iNo9d35x/semantic-v203a',
 'v204c':'gcc-packed-ctor-v204.pRbldIFR/semantic-v204c',
}
EXTRA=(
 ('PDP6-GCC-SC-TRANSACTIONS-20261206-V205.json','gcc-packed-sc-v205.BqNSuPN2/grid-v205','sc-dynamic'),
 ('PDP6-GCC-SC-ROOT-TRANSACTIONS-20261206-V206.json','gcc-sc-static-v206.9FO7K1gx/grid-v206','sc-root'),
 ('PDP6-GCC-LARGE-LOCAL-OFFSET-20261206-V207.json','gcc-derived-provenance-v207.BSkyJcPn/large-grid-v207','rh18'),
)
ARTIFACTS=(('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),
           ('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),
           ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),
           ('simh.log','simh_log_sha256'))


def read(p):return json.loads(p.read_text())


def reconcile(root,prior,sources,work,prefix,env):
    name='DAIMOS/userland/Makefile';current=root/name
    old=work/'before-v208-userland-Makefile'
    require(sha(old)==prior['source_sha256'][name],'old integration hash')
    text=current.read_text()
    edits=(
      (' $(USERLAND_BUILD)/check/edcore/edcore_line_s6.s $(USERLAND_BUILD)/check/edcore/edcore_line_a7.s',''),
      (' edcore/edcore_line_s6.c',''),
      ('$(USERLAND_BUILD)/check/edcore/edcore_line_s6.s $(USERLAND_BUILD)/check/edcore/edcore_line_a7.s: edcore/edcore.h edcore/edcore_line_v1.inc\n',''),
      (' %/edcore/edcore_line_s6.dobj',''),(' edcore/edcore_line_v1.inc',''))
    for a,b in edits:
        require(text.count(a)==1,'unreviewed EDCORE change')
        text=text.replace(a,b)
    # Independently added DSH image-size check; not a compiler change.
    for addition in ('DXRCHECK ?= dxrcheck\n',
                     'ifeq ($(COMPILER),gcc)\n\t@set -e; report=`$(DXRCHECK) "$@"` || { rm -f "$@"; exit 1; }; \\\n\timage=`printf \'%s\\n\' "$$report" | sed -n \'s/^DXR image=\\([0-7][0-7]*\\).*/\\1/p\'`; \\\n\tbss=`printf \'%s\\n\' "$$report" | sed -n \'s/^.* bss=\\([0-7][0-7]*\\).*/\\1/p\'`; \\\n\ttest -n "$$image" && test -n "$$bss" || { rm -f "$@"; exit 1; }; \\\n\ttotal=$$((0$$image + 0$$bss + 02020)); \\\n\tif test "$$total" -gt $$((040000)) || test "$$((0$$image))" -gt $$((036000)); then \\\n\t\techo "DSH exceeds 16K initial VM or 036000 image limit: $$report, initial=$$total words" >&2; \\\n\t\trm -f "$@"; exit 1; \\\n\tfi; \\\n\techo "DSH GCC: $$total/16384 initial VM words (including editor, BSS and EXEC stack)"\nendif\n'):
        require(text.count(addition)==1,'DSH extent-check identity')
        text=text.replace(addition,'')
    require(text==old.read_text(),'unreviewed Makefile delta')
    gcc=prefix/'bin/pdp10-dec-none-gcc';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    selection=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            flags=['-std=gnu99','-Os','-march='+arch,'-mlong-long-%dbit'%bits]
            key=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            actual=subprocess.check_output([gcc,*flags,'-print-libgcc-file-name'],env=env,text=True).strip()
            make=subprocess.check_output(['make','-s','--no-print-directory','-f','Makefile','-f','-',
                '__gcc_v208_check','COMPILER=gcc','PDP10_GCC='+str(gcc),'GCCFLAGS='+' '.join(flags)],
                input="__gcc_v208_check:\n\t@printf '%s\\n' '$(GCC_LINK_LIB)'\n",
                cwd=current.parent,env=env,text=True,timeout=30).strip()
            require(Path(actual).resolve()==Path(make).resolve()==(lib/key).resolve(),'archive selection')
            selection.append(dict(arch=arch,bits=bits,archive=key,sha256=sha(lib/key)))
    sources[name]=sha(current)
    return dict(old_sha256=sha(old),new_sha256=sources[name],delta='EDCORE line editor and DSH image-size guard',
                selection=selection,boot_or_userland_build_qualified=False)


def classify(w,relocated,linked):
    op,ac,ind,x,y=w>>27,(w>>23)&15,(w>>22)&1,(w>>18)&15,w&H
    code='%03o'%op
    ordinary=P['ordinary_operands'](code)
    if ordinary==('immediate',):loc='immediate'
    elif ind or x:loc='effective-unknown'
    elif relocated and not linked:loc='relocation-unknown'
    else:loc='ac' if y<16 else 'core'
    alias='index-ac' if x and x==ac else 'operand-ac' if loc=='ac' and y==ac else 'none'
    # Operand residency for immediate operations means the resolved E,
    # never the address of an operand fetch. I/X still need evaluation.
    return (code,ac,ind,x,loc,alias,int(relocated))


def family(op):
    if 0o133<=op<=0o137:return 'byte-pointer'
    if 0o140<=op<=0o177:return 'floating'
    if 0o220<=op<=0o237:return 'multiply-divide'
    if 0o240<=op<=0o246:return 'shift-count'
    if op==0o251:return 'block-length-overlap'
    if op in (0o260,0o261,0o262,0o263):return 'stack'
    if op==0o256:return 'execute'
    if 0o254<=op<=0o267 or 0o300<=op<=0o377 or 0o600<=op<=0o677:return 'control'
    return 'ordinary-word'


def price(shape,sampled,forms,byop):
    code,ac,ind,x,loc,alias,rel=shape;op=int(code,8)
    if op==0o254 and ac==4:
        return dict(status='terminal',family='halt',evidence=[],reason='no next IT0')
    require(code in sampled,'unsampled opcode '+str(shape))
    fam=family(op)
    ordinary=P['ordinary_operands'](code)
    if fam in ('byte-pointer','floating','multiply-divide','shift-count','block-length-overlap','stack','execute','control'):
        status='context-family'
        reason='pointer/operands/outcome/flags/sequence required'
    elif ind or x:
        status='context-address';reason='effective residency and carry/indirection required'
    elif loc=='relocation-unknown':
        status='context-relocation';reason='archive member not linked at a particular address'
    elif alias!='none':
        status='context-alias';reason='isolated distinct-operand model does not imply alias coverage'
    elif loc in ordinary and (code,loc,'direct') in forms:
        samples=forms[code,loc,'direct']
        return dict(status='fixed-class',family=fam,reason='isolated direct class; not whole-program timing',
                    evidence=sorted({n for _,n in samples}),sample_count=len(samples),
                    sample_min=min(t for t,_ in samples),sample_max=max(t for t,_ in samples))
    else:
        status='context-other';reason='no matching ordinary direct class; explicit review required'
    return dict(status=status,family=fam,reason=reason,evidence=sorted(byop[code]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    prior=read(PARENT);root=ROOT.parent;prefix=a.prefix.resolve()
    # a.work is the versioned directory with the exact prior Makefile.
    w=a.work;require(w.is_dir(),'work root')
    sources=dict(prior['source_sha256'])
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','MAKEFLAGS','MFLAGS','SIMH_PDP6'):env.pop(n,None)
    integration=reconcile(root,prior,sources,w,prefix,env)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/n)==h,'tool drift '+n)
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 identity')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    v206=M/'PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json'
    v205=M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json'
    j206,j205=read(v206),read(v205)
    require(sha(v206)==prior['parent_sha256'] and sha(v205)==j206['parent_sha256'],'parent chain')
    require(sha(M/MAIN)==j205['manifests'][MAIN],'main ledger')
    jobs=[]
    for r in read(M/MAIN)['rows']:
        ver=r['artifact_origin']
        name='%s%d-%s-%s-%s'%('' if ver.endswith('-extra') else 'candidate-',r['bits'],r['arch'],r['opt'],Path(r['fixture']).stem)
        jobs.append(('main-'+name,r,a.artifact_root/ORIGINS[ver]/name))
    require(len(jobs)==844,'main domain')
    for name,base,tag in EXTRA:
        parent=prior if tag=='rh18' else j206 if tag=='sc-root' else j205
        require(sha(M/name)==parent['manifests'][name],'extra ledger')
        for r in read(M/name)['rows']:
            ident=('%s-'%r['kind'] if 'kind' in r else '')+'%d-%s-%s'%(r['bits'],r['arch'],r['opt'])
            jobs.append((tag+'-'+ident,r,a.artifact_root/base/ident))
    require(len(jobs)==924 and len({j[0] for j in jobs})==924,'natural domain')
    for _,r,d in jobs:
        for name,key in ARTIFACTS:require(sha(d/name)==r[key],'artifact drift '+str(d/name))

    # Reuse the proven v165 assembler instrumentation, rebuilt from
    # the current unchanged DAS source. Bind it to the old trace source.
    g4=read(M/'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json')
    require(sha(M/RUNTIME)==g4['evidence_sha256']['words'],'runtime provenance')
    rt=read(M/RUNTIME)
    das=root/'das/das.c'
    require(sha(das)==rt['source_sha256']['das/das.c']==sources['das/das.c'],'DAS identity')
    private=w/'das-trace-v208.c'
    private.write_text(V['instrument'](das.read_text()),encoding='ascii')
    require(sha(private)==rt['private_source_sha256'],'instrumentation identity')
    binary=w/'das-trace-v208'
    subprocess.run(['cc','-O2','-DDAS_HOST','-o',binary,private],check=True)
    arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']}
    runtime={}
    for r in rt['rows']:
        key=(r['archive'],r['offset'])
        obj=arcs[key[0]]['members'][key[1]]
        classes=['?']*len(obj['text'])
        for i,op,ac,ind,x,y,rels in r['instructions']:
            require(classes[i]=='?' and obj['text'][i]==(int(op,8)<<27|ac<<23|ind<<22|x<<18|y),'runtime instruction identity')
            classes[i]='I'
        for i,k,v in r['noncode']:
            require(classes[i]=='?' and obj['text'][i]==int(v,8),'runtime noncode identity')
            classes[i]=k
        require('?' not in classes,'runtime provenance gap')
        runtime[key]=(obj,classes,r)
    require(len(runtime)==263,'runtime domain')

    # Deduplicate only byte-identical assembly AND original object.
    # This is not a deduplication of unproved source equivalence.
    distinct={}
    for _,r,d in jobs:distinct.setdefault((r['assembly_sha256'],r['object_sha256']),d/'oracle.s')
    traces=w/'traces-v208';traces.mkdir()
    def trace_one(item):
        key,assembly=item
        d=traces/key[1]
        # An assembly with comments can have an identical object.
        d=traces/(key[0]+'-'+key[1]);d.mkdir()
        obj=d/'oracle.dobj';log=d/'trace.log'
        with log.open('wb') as out:
            subprocess.run([binary,'-B','-F','-C','-O',obj,assembly],stdout=out,stderr=subprocess.STDOUT,
                           env=env,check=True,timeout=60)
        require(sha(obj)==key[1],'strict assembler object drift '+str(assembly))
        o=O['object_data'](O['words'](obj))
        classes,replacements=V['trace'](log,o['text']+o['data'])
        require('I' not in classes[len(o['text']):],'instruction in DATA')
        return key,(o,classes[:len(o['text'])],dict(assembly_sha256=key[0],object_sha256=key[1],
                       trace_sha256=sha(log),text_classes=dict(Counter(classes[:len(o['text'])])),
                       data_classes=dict(Counter(classes[len(o['text']):])),rewrites=replacements))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        traced=dict(pool.map(trace_one,distinct.items()))
    print('PASS strict assembler provenance',len(traced),'distinct assembly/object pairs',flush=True)
    main=a.artifact_root/'gcc-packed-sc-v205.BqNSuPN2/semantic-v205a'
    startup=[]
    for name,src in (('crt',ROOT/'support/crt0-upstream-v1.s'),('abort',ROOT/'support/abort-v1.s')):
        obj=main/(name+'.dobj')
        key=(sha(src),sha(obj));_,entry=trace_one((key,src))
        startup.append(entry)
    # Form inventory for unextracted members as well as linked images.
    def forms_of(obj,classes,words,linked):
        rels={off for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
        out=Counter()
        for i,k in enumerate(classes):
            if k=='I':out[classify(words[i],i in rels,linked)]+=1
        return out
    all_rt=Counter();member_rows=[]
    for key,(obj,classes,r) in sorted(runtime.items()):
        fs=forms_of(obj,classes,obj['text'],False)
        all_rt.update(fs)
        member_rows.append(dict(archive=key[0],offset=key[1],object_sha256=r['object_sha256'],
                                forms=[[list(k),n] for k,n in sorted(fs.items())]))
    def linked_job(job):
        ident,r,d=job
        obj,classes,_=traced[r['assembly_sha256'],r['object_sha256']]
        raw='raw72/' if r['bits']==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a')
        roots=[startup[0][0],obj,startup[1][0]]
        objects,selected,defs=O['resolve'](roots,{k:arcs[k] for k in keys})
        require([list(x) for x in selected]==r['selected'],'archive extraction identity')
        tw,dw,bw,addr,image=O['replay_image'](objects,defs,0o1000)
        require({s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}==addr,'map replay')
        D=C['T']['D']
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),
              D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](d/'guest.dxr'))==want,'image replay '+ident)
        fs=Counter();cc=Counter();pos=0;counts=Counter()
        kinds=[startup[0][1],classes,startup[1][1]]+[runtime[k][1] for k in selected]
        for j,(o,k) in enumerate(zip(objects,kinds)):
            part=image[pos:pos+len(o['text'])]
            f=forms_of(o,k,part,True)
            fs.update(f);counts.update(k)
            if j==1:cc.update(f)
            pos+=len(part)
        require(pos==tw,'linked TEXT extent')
        return dict(configuration=ident,image_sha256=r['image_sha256'],assembly_sha256=r['assembly_sha256'],
                    object_sha256=r['object_sha256'],text_classes=dict(counts),
                    forms=[[list(k),n] for k,n in sorted(fs.items())],
                    compiler_forms=[[list(k),n] for k,n in sorted(cc.items())])
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(linked_job,jobs))
    print('PASS exact linked image/map replay',len(rows),flush=True)
    sampled,fixed,hashes=P['evidence']()
    byop=defaultdict(set)
    for n,h in hashes.items():
        require(sha(M/n)==h,'sample drift')
        with (M/n).open() as f:
            for r in csv.DictReader(f,delimiter='\t'):byop[r['opcode_octal']].add(n)
    natural=Counter();compiler=Counter()
    for r in rows:
        natural.update({tuple(k):n for k,n in r['forms']})
        compiler.update({tuple(k):n for k,n in r['compiler_forms']})
    inventory=[]
    for k in sorted(set(natural)|set(all_rt)):
        pr=price(k,sampled,fixed,byop)
        inventory.append(dict(form=list(k),linked_instances=natural[k],compiler_instances=compiler[k],
                              runtime_member_instances=all_rt[k],**pr))
    states=Counter(x['status'] for x in inventory)
    for n,h in sources.items():require(sha(root/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-emitted-price-v208',parent_sha256=sha(PARENT),
        cc1_sha256=sha(lib/'cc1'),source_sha256=sources,
        tools_sha256=prior['tools_sha256'],archive_sha256=prior['archive_sha256'],
        script_sha256=sha(Path(__file__)),trace_tool_sha256=sha(ROOT/'tools/audit-gcc-pdp6-runtime-words-v165.py'),
        private_source_sha256=sha(private),private_binary_sha256=sha(binary),
        runtime_manifest_sha256=sha(M/RUNTIME),timing_manifest_sha256=hashes,
        userland_makefile_reconciliation=integration,configurations=len(rows),
        distinct_assembly_object_pairs=len(traced),runtime_members=len(runtime),
        traced_objects=[v[2] for v in traced.values()]+[v[2] for v in startup],
        rows=rows,runtime_rows=member_rows,forms=inventory,form_states=dict(states),
        linked_opcodes=sorted({k[0] for k in natural}),runtime_opcodes=sorted({k[0] for k in all_rt}),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(inventory),'normalized encoded forms;',dict(states),flush=True)


if __name__=='__main__':main()
