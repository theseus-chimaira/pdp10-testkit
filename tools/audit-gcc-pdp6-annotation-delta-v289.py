#!/usr/bin/env python3
"""Compare all v261/v287 annotated output, retaining every changed record.

Stable MD identity is not proof of semantic equivalence. Anonymous
successors are reported separately and never silently normalized.
For changed code compare annotation multisets, not positional records.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
NEW='2d05e01950dfd183f5dece8cb7818a3982529919353f156981dd3fe91fde5006'
PAT=re.compile(r';\s*(\d+)\s+(\S+?)(?:/(\d+))?\s+\[length = (\d+)\]$')
MD=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-md-v122.py'))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def parse(text):
    rows=[]
    payload=[]
    for line in text.splitlines():
        m=PAT.search(line)
        if m:
            rows.append((int(m[1]),m[2],m[3] or '',int(m[4]),line[:m.start()].rstrip()))
            payload.append(line[:m.start()].rstrip())
        else:
            require('[length = ' not in line,'unparsed annotation '+line)
            payload.append(line.rstrip())
    return rows,payload


def name_map(defs):
    names=defaultdict(list)
    for d in defs:
        for g in d.get('generated',[]):
            if g['role']=='insn':
                names[g['name']].append(d)
    return names


def rtl_shape(d):
    n=MD['parse'](d['source'])[0]
    # Preserve the whole RTL pattern including constraints. A change to
    # constraints must not qualify as a pure anonymous source relocation.
    i=2 if d['kind'] in ('define_insn','define_insn_and_split') else 1
    return (d['kind'],str(n[i]),d.get('guard',''))


def pairs(c):
    return [dict(key=list(k),count=n) for k,n in sorted(c.items())]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('build','prefix','scan-work','scan-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    a.work.mkdir()
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    g=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(f)==OLD and sha(g)==NEW,'anchors')
    old=load(f);new=load(g)
    require(sha(a.scan_report)==new['reports']['scan-r2-v288.json'],'scan')
    scan=load(a.scan_report)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==sha(a.build/'cc1')==new['cc1_sha256'],'compiler')
    p=M/'PDP6-GCC-MD-INVENTORY-20261207-V260.json'
    require(sha(p)==old['manifest_sha256'][p.name],'old MD inventory')
    prior=load(p)
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    gen=a.build/'insn-output.c'
    import subprocess
    require(subprocess.check_output([a.build/'genoutput','pdp10.md'],cwd=md.parent)==gen.read_bytes(),'generated output')
    require(subprocess.check_output([a.build/'gencodes','pdp10.md'],cwd=md.parent)==(a.build/'insn-codes.h').read_bytes(),'generated codes')
    defs,atoms=MD['inventory'](md,gen.read_text())
    om=name_map(prior['definitions']);nm=name_map(defs)
    olddefs={d['id']:d for d in prior['definitions']}
    newdefs={d['id']:d for d in defs}
    shape=defaultdict(list)
    for d in defs:
        if not d['name'] and d.get('generated'):
            shape[rtl_shape(d)].append(d)
    successors={}
    for d in prior['definitions']:
        if d['id'] not in newdefs and not d['name'] and d.get('generated'):
            matches=shape[rtl_shape(d)]
            if len(matches)==1:
                successors[d['id']]=matches[0]['id']
    def resolve(table, row):
        # final.c:print_rtl_with_bb's -dp output appends the one-based
        # alternative iff insn_data[num].n_alternatives is greater than 1.
        # This disambiguates the two *HLL definitions without guessing
        # from their identical textual names.
        out=[]
        for d in table.get(row[1],[]):
            for g in d.get('generated',[]):
                if g['role']!='insn' or g['name']!=row[1]:
                    continue
                n=g['alternatives']
                if (not row[2] and n<=1) or (row[2] and n>1 and 1<=int(row[2])<=n):
                    out.append(d)
        return out

    def classify(x,y):
        if x==y:return 'EXACT'
        if x[4]!=y[4]:return 'PAYLOAD_CHANGED'
        u=resolve(om,x);v=resolve(nm,y)
        if len(u)!=1 or len(v)!=1:
            return 'UNRESOLVED_MD_NAME'
        u,v=u[0],v[0]
        if u['id']==v['id']:
            identity='SAME_MD'
        elif successors.get(u['id'])==v['id']:
            identity='RTL_SHAPE_SUCCESSOR'
        else:
            identity='DIFFERENT_MD'
        if x[2]!=y[2]:return identity+'_ALT'
        if x[3]!=y[3]:return identity+'_LENGTH'
        if u['sha256']!=v['sha256']:return identity+'_SOURCE'
        if x[1]!=y[1]:return identity+'_NAME'
        return identity+'_UID'

    require(len(resolve(om,(0,'*HLL','1',1,'')))==1 and len(resolve(nm,(0,'*HLL','1',1,'')))==1,'HLL alternative identity')
    require(not resolve(nm,(0,'*HLL','3',1,'')),'invalid HLL alternative')
    oldwork=Path(old['private_work'])/'annotated-v261'
    stats=Counter();lengths=Counter();cells=[]
    changed_forms=Counter();unresolved=Counter()
    for r in scan['rows']:
        name=r['cell']
        p=oldwork/name/'oracle.s';q=a.scan_work/name/'annotated.s'
        require(sha(p)==r['old_annotation_sha256'] and sha(q)==r['annotation_sha256'],'annotation input '+name)
        x,xp=parse(p.read_text());y,yp=parse(q.read_text())
        require(len(x)==r['old_annotation_count'] and len(y)==r['annotation_count'],'extent '+name)
        c=Counter();delta=[]
        if r['status']=='IDENTICAL_ASSEMBLY':
            require(len(x)==len(y),'record count '+name)
            for i,(u,v) in enumerate(zip(x,y)):
                kind=classify(u,v)
                c[kind]+=1
                if kind!='EXACT':
                    delta.append([i,kind,list(u),list(v)])
                    if u[3]!=v[3]:lengths[(u[1],v[1],u[3],v[3])]+=1
                    if kind.startswith(('UNRESOLVED','DIFFERENT','PAYLOAD')):unresolved[(kind,u[1],v[1])]+=1
            payload_same=xp==yp
        else:
            require(r['status']=='CHANGED_OBJECT','unknown status')
            # The full annotated output remains bound. Count exact
            # old/new form and length populations without forcing a pairing.
            u=Counter((z[1],z[2],z[3]) for z in x)
            v=Counter((z[1],z[2],z[3]) for z in y)
            for k,n in (u-v).items():changed_forms[('OLD',*k)]+=n
            for k,n in (v-u).items():changed_forms[('NEW',*k)]+=n
            delta=dict(removed=pairs(u-v),added=pairs(v-u))
            c['CHANGED_OBJECT_CELL']=1
            payload_same=False
        d=a.work/(name+'.json')
        d.write_text(json.dumps(delta,sort_keys=True)+'\n')
        cells.append(dict(cell=name,status=r['status'],old_count=len(x),new_count=len(y),
                          payload_identical=payload_same,classes=dict(c),delta_sha256=sha(d)))
        stats.update(c)
    require(len(cells)==924,'domain')
    require(sha(cc)==new['cc1_sha256'],'compiler drift')
    inventory=dict(cc1_sha256=sha(cc),md_sha256=sha(md),generated_sha256=sha(gen),
                   definitions=defs,atoms=atoms)
    out=a.work/'inventory-v289.json'
    out.write_text(json.dumps(inventory,sort_keys=True,indent=2)+'\n')
    report=dict(schema='gcc-pdp6-annotation-delta-v289',parent_sha256=NEW,
                historical_sha256=OLD,cc1_sha256=sha(cc),script_sha256=sha(__file__),
                inventory_sha256=sha(out),old_inventory_sha256=sha(M/'PDP6-GCC-MD-INVENTORY-20261207-V260.json'),
                source_md_sha256=sha(md),generated_output_sha256=sha(gen),
                cells=cells,classes=dict(stats),length_deltas=pairs(lengths),
                unresolved_pairs=pairs(unresolved),changed_object_forms=pairs(changed_forms),
                anonymous_successor_candidates=successors,
                definitions=len(defs),generated_rows=sum(len(d.get('generated',[])) for d in defs),
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(stats),'unresolved',sum(unresolved.values()),
          'payload identical',sum(r['payload_identical'] for r in cells),flush=True)


if __name__=='__main__':
    main()
