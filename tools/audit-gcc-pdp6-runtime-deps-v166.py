#!/usr/bin/env python3
"""Exercise every shipped member as an archive extraction root.

The independent oracle uses DOBJ1 records, not DLINK output or a linker
map, to resolve definitions, lay out sections, and apply relocations.
No guest execution or arbitrary dynamic operand coverage is asserted.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
BUILD=M/'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json'
PARENT=M/'PDP6-GCC-RUNTIME-WORDS-20261205-V165.json'
T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-build-v164.py'))
O,sha,require=T['O'],T['sha'],T['require']
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,obj,read=(H[k] for k in
    ('sixbit','halves','symbol','record','object_words','read'))
write=H['H']['write']
MASK=0o777777
EXTERNAL='dsys_writechar'
ADDRESS=0o700000


def profile(archive,arch,bits):
    raw='raw72/' if bits==72 else ''
    freestanding=raw+'freestanding/'
    libgcc=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
    names=[archive,libgcc,freestanding+'libp10c-v2.a',
           freestanding+'libp10math-v1.a']
    if bits==71:
        names += [freestanding+'libp10fp36-pdp6-v1.a',
                  freestanding+'libp10fp36-signed-df-pdp6-v1.a']
    if archive.endswith('libp10stdio-daimos-v1.a'):
        names += [freestanding+'libp10stdio-v2.a']
    return list(dict.fromkeys(names))


def oracle(root,providers,archives,base,external):
    loaded=[('root',0,root)]
    deps=[]
    def definitions():
        defs={}
        for i,(_,_,o) in enumerate(loaded):
            for name,kind,sec,val in o['symbols']:
                if kind==1:
                    require(name not in defs,'duplicate selected definition '+name)
                    defs[name]=(i,sec,val)
        if external:
            require(EXTERNAL not in defs,'external collides')
            defs[EXTERNAL]=(-1,0,ADDRESS)
        return defs
    while True:
        defs=definitions()
        pending=None
        for i,(a,off,o) in enumerate(loaded):
            references={r[4] for r in o['relocs'] if r[1] in (2,4)}
            for si,(name,kind,sec,val) in enumerate(o['symbols'],1):
                if kind==2 and si in references and name not in defs:
                    pending=(i,name)
                    break
            if pending:break
        if not pending:break
        i,name=pending
        for a in providers:
            ar=archives[a]
            if name in ar['index']:
                off=ar['index'][name]
                require((a,off) not in [(x,y) for x,y,_ in loaded],
                        'selected member does not resolve '+name)
                deps.append([i,name,a,off])
                loaded.append((a,off,ar['members'][off]))
                break
        else:raise ValueError('unresolved runtime import '+name)
    starts=[{} for _ in loaded]
    end=0
    sizes=[]
    for sec in (1,2,3):
        start=end
        for i,(_,_,o) in enumerate(loaded):
            starts[i][sec]=end
            end+=len(o['text' if sec==1 else 'data']) if sec!=3 else o['bss']
        sizes.append(end-start)
    t,d,b=sizes
    image=[w for sec in ('text','data') for _,_,o in loaded for w in o[sec]]
    bitmap=[0]*((t+d+35)//36)
    def value(name):
        i,sec,val=defs[name]
        return val if sec==0 else base+starts[i][sec]+val
    edges=[]
    for i,(_,_,o) in enumerate(loaded):
        for sec,typ,target,off,sym,add in o['relocs']:
            loc=starts[i][sec]+off
            if typ==1:
                v=base+starts[i][target]+add
                relative=True
            elif typ==2:
                name=o['symbols'][sym-1][0]
                v=value(name)+add
                relative=defs[name][1]!=0
                edges.append([i,sec,off,name,defs[name][0],defs[name][1],add])
            else:raise ValueError('unexpected runtime relocation')
            image[loc]=(image[loc]&~MASK)|(v&MASK)
            if not base and relative:bitmap[loc//36]|=1<<(35-loc%36)
    words=[sixbit('DXR2  ')&~MASK,halves(t+d,b),
           halves(t,sixbit('TX2   ')>>18),*image,*bitmap]
    return words,{n:value(n) for n in defs},loaded,deps,edges


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    w.mkdir()
    parent=json.loads(PARENT.read_text());build=json.loads(BUILD.read_text())
    require(parent['parent_sha256']==sha(BUILD),'build ancestry')
    for k,h in parent['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in parent['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archives={}
    members={}
    for k,v in build['archives'].items():
        require(sha(lib/k)==v['sha256'],'archive drift '+k)
        archives[k]=O['archive'](lib/k)
        for m in v['members']:members[k,m['offset']]=m
    traces={(r['archive'],r['offset']):r for r in parent['rows']}
    require(set(traces)==set(members),'trace domain')
    jobs=[]
    for (archive,off),m in sorted(members.items()):
        bits=72 if 'raw72/' in archive else 71
        archs=('base','pdp6') if 'freestanding/' in archive else (
            'pdp6' if archive.startswith('pdp6/') else 'base',)
        for arch in archs:
            jobs.append((archive,off,arch,bits))
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    link=prefix/'bin/dlink'
    def run(job):
        archive,off,arch,bits=job
        m=members[archive,off]
        providers=profile(archive,arch,bits)
        names=[e['name'] for e in m['exports']]
        syms=[symbol(1,1,'g4root',0)]+[symbol(2,0,n,0) for n in names]
        # HALT first: this is a link fixture, not a call harness.
        rootwords=obj(1,[H['HALT']]+[0o201040000000]*len(names),[],0,syms,
                    [record(1,i+1,2,0,i+2,0) for i in range(len(names))],1)
        ro=O['object_data'](rootwords)
        external=archive.endswith('libp10stdio-daimos-v1.a')
        d=w/'cases'/archive/('%06o'%off)/arch
        d.mkdir(parents=True)
        f=d/'root.dobj';write(f,rootwords)
        amap=d/'external.map'
        if external:amap.write_text('%s %o\n'%(EXTERNAL,ADDRESS),encoding='ascii')
        cells=[]
        for base in (0,0o20):
            want,defs,loaded,deps,edges=oracle(ro,providers,archives,base,external)
            require((loaded[1][0],loaded[1][1])==(archive,off),'target not first')
            out=d/('image-%o.dxr'%base);mp=d/('image-%o.map'%base)
            cmd=[link,'--integer-abi=%d'%bits,'-b','%o'%base,'-o',out,'-M',mp]
            args=[f,*[lib/k for k in providers]]
            if external:cmd+=['-A',amap]
            with (d/('link-%o.log'%base)).open('wb') as log:
                subprocess.run(list(map(str,cmd+args)),env=env,stdout=log,
                    stderr=subprocess.STDOUT,check=True,timeout=30)
            require(read(out)==want,'image oracle '+str(job))
            actual={s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())}
            require(actual==defs,'map oracle '+str(job))
            cells.append(dict(base=base,image_sha256=sha(out),map_sha256=sha(mp),
                loaded=[[a,o] for a,o,_ in loaded[1:]],extractions=deps,
                symbol_relocations=edges))
            if external:
                bad=d/('missing-%o.dxr'%base)
                r=subprocess.run(list(map(str,[link,'--integer-abi=71','-b','%o'%base,
                         '-o',bad,*args])),env=env,capture_output=True,timeout=30)
                require(r.returncode!=0 and not bad.exists() and EXTERNAL.encode() in r.stderr,
                        'missing console service control')
        return dict(archive=archive,offset=off,arch=arch,bits=bits,object_sha256=m['object_sha256'],
                    providers=providers,root_sha256=sha(f),external=external,cells=cells)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(run,jobs))
    require(len(rows)==306,'profile count')
    # Review all actual symbolic relocations, not just declared imports.
    imports=Counter();calls=Counter();callback=[];controls=Counter();form_counts=Counter()
    operands=Counter();addressed_samples=Counter()
    direct_local=direct_external=never_branch=0
    price=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v1.py'))
    sampled,forms,hashes=price['evidence']()
    for key,r in sorted(traces.items()):
        m=members[key];o=archives[key[0]]['members'][key[1]]
        classes={i:'I' for i,*_ in r['instructions']}
        classes.update({i:k for i,k,_ in r['noncode']})
        for i,op,ac,ind,x,y,rels in r['instructions']:
            form_counts[(op,ind,bool(x),'reloc' if rels else 'absolute')]+=1
            # Ordinary pricing categories are based on the instruction
            # semantics, not on treating every Y field as a memory address.
            ordinary=price['ordinary_operands'](op)
            if ordinary==('immediate',):
                operand='immediate'
            elif ordinary==('ac','core'):
                if ind or x:operand='dynamic-word'
                elif rels:operand='relocated-word'
                else:operand='ac' if y<16 else 'core'
            else:operand='special'
            af=price['ADDRESS'][2*ind+bool(x)]
            operands[(op,operand,af)]+=1
            if operand in ('immediate','ac','core'):
                addressed_samples[(op,operand,af,bool(forms.get((op,operand,af))))]+=1
            elif operand in ('dynamic-word','relocated-word'):
                # Both possible final operand residencies are retained.
                for loc in ordinary:
                    addressed_samples[(op,loc,af,bool(forms.get((op,loc,af))))]+=1
            if op=='260':
                if ind or x:
                    require(not ind and x==4 and y==0 and not rels and
                        m['member'] in ('p10stdio-format-v2','p10stdio-format-v3'),
                        'unknown computed call')
                    before={z[0]:z for z in r['instructions']}
                    require(before[i-1][1:6]==['200',1,0,8,4] and
                            before[i-3][1:6]==['336',4,0,8,3],
                            'callback context drift')
                    callback.append(dict(archive=key[0],member=m['member'],offset=i,
                        source=m['source'],source_sha256=m['source_sha256'],
                        context=[before[j] for j in range(i-3,i+1)]))
                    calls['callback']+=1
                elif rels and rels[0][0]==2:calls['import']+=1
                elif rels and rels[0][0]==1:calls['local']+=1
                else:calls['other']+=1
            for typ,target,sym,add in rels:
                if typ==2:
                    imports[o['symbols'][sym-1][0]]+=1
            n=int(op,8)
            direct_family=(op in ('254','255','260') or
                     0o320<=n<=0o327 or 0o340<=n<=0o347 or 0o360<=n<=0o367)
            if direct_family or op=='263':
                controls[op]+=1
            if direct_family and not ind and not x and not (op=='254' and ac==4):
                if n in (0o320,0o340,0o360):
                    require(not rels and y==0,'unexpected never-branch operand')
                    never_branch+=1
                    continue
                require(len(rels)==1,'unclassified direct control target')
                typ,target,sym,add=rels[0]
                if typ==1:
                    require(target==1 and classes.get(add)=='I','non-code direct target')
                    direct_local+=1
                elif typ==2:
                    direct_external+=1
                else:raise ValueError('unsupported direct control relocation')
            if op=='263':
                require(ac==15 and not ind and not x and y==0 and not rels,
                        'unexpected return form')
    # Check every imported direct control target in the linked domain.
    # This includes tail transfers, not only PUSHJ.
    for row in rows:
        cell=row['cells'][0]
        for i,sec,off,name,di,target_sec,add in cell['symbol_relocations']:
            if i==0 or sec!=1:continue
            key=tuple(cell['loaded'][i-1])
            tr=traces[key]
            ins=next((x for x in tr['instructions'] if x[0]==off),None)
            if ins is None:continue
            n=int(ins[1],8)
            if not (ins[1] in ('254','255','260') or
                0o320<=n<=0o327 or 0o340<=n<=0o347 or 0o360<=n<=0o367):continue
            if ins[3] or ins[4]:continue
            if di==-1:
                require(name==EXTERNAL and row['external'] and add==0,'unexpected OS call')
                continue
            require(di>0 and target_sec==1,'control import is not TEXT')
            dest=tuple(cell['loaded'][di-1])
            e=next(e for e in members[dest]['exports'] if e['name']==name)
            require(any(z[0]==e['value']+add for z in traces[dest]['instructions']),
                    'imported control target not instruction')

    require(len(callback)==4 and len(imports)==19,'dependency domain drift')
    # Prior sample tables: numeric coverage only, not a claim that the
    # dynamic operand domain is priced by matching an opcode.
    observed={i[1] for r in traces.values() for i in r['instructions']}
    report=dict(schema='gcc-pdp6-runtime-dependencies-g4b2-v166',
        parent_sha256=sha(PARENT),build_sha256=sha(BUILD),tool_sha256=sha(Path(__file__)),
        source_sha256=parent['source_sha256'],tools_sha256=parent['tools_sha256'],
        rows=rows,member_instances=len(members),profile_cases=len(rows),
        fixed_and_relative_links=2*len(rows),external_negative_cases=2*sum(r['external'] for r in rows),
        imported_instruction_relocations=dict(imports),calls=dict(calls),callbacks=callback,
        control_opcodes=dict(controls),direct_local_targets=direct_local,
        direct_symbol_targets=direct_external,never_branch_sites=never_branch,
        encoded_forms=[[*k,v] for k,v in sorted(form_counts.items())],
        semantic_operand_categories=[[*k,v] for k,v in sorted(operands.items())],
        ordinary_sample_candidates=[[*k,v] for k,v in sorted(addressed_samples.items())],
        numeric_sample_coverage=dict(sampled=sorted(observed&sampled),
             missing=sorted(observed-sampled),sample_sha256=hashes),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(members),'member roots;',len(rows),'profiles;',2*len(rows),'exact image/map links')
    print('calls',dict(calls),'imports',len(imports),'numeric sample gaps',sorted(observed-sampled))
    print('external negative cases',report['external_negative_cases'])
    print('direct local/symbol control targets',direct_local,direct_external)
    print('operand categories',len(operands),'ordinary sample gaps',sum(not k[-1] for k in addressed_samples))


if __name__=='__main__':main()
