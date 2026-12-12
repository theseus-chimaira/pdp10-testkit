#!/usr/bin/env python3
"""Inventory matching assembler labels in frozen GCC and KCC Phase H objects.

Counts are textual instruction lines, not encoded word prices or dynamic
counts. Labels are matched conservatively; unmatched names and different
layouts remain open. No source or timing equivalence is inferred.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args(); outpath=a.out; M=a.root/'manifests'; sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p,h):
    assert sha(p)==h,p
    return json.loads(p.read_text())
manifest=load(M/'PDP6-GCC-PHASE-H-KCC-COMPATIBILITY-20261209-V665.json','d0e413ab2b723e8b3b087e140b870eaeae9d4a828b55cc2b4564d96f615ba01e')
c=manifest['reports']['classification-v664.json']; classification=load(Path(c['path']),c['sha256'])
kp=Path('/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/kcc-v994/report.json'); k=load(kp,'36ad7ff6536f249b18043cf88ee6bf3882786801f70a029fbda31d5ef2791ce6'); kr={r['cell']:r for r in k['rows']}
g=load(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json','ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9'); gr={r['variants']['O1']['cell']:r['variants']['O1'] for r in g['rows']}
gp=Path('/home/theseus/tmp/gcc-phase-h-volatile-halfword-production-v1028.hk6Q66/matrix-v1031/report.json'); identity=load(gp,'f3088553ea26c8615c220cffc7998b7a21756f48092dc31973524110739b1308'); new_rows={r['cell']:r for r in identity['rows']}; assert len(new_rows)==1024

def blocks(path):
    text=False; name=None; b={}; labels=set()
    for i,line in enumerate(path.read_text().splitlines(),1):
        line=line.split(';',1)[0].strip()
        if line.startswith(('.text','.data','.bss','.section')):
            text=line=='.text'; name=None; continue
        if not text or not line:continue
        m=re.match(r'^([A-Za-z_$][\w$%]*):\s*(.*)$',line)
        if m:
            name=m[1].removeprefix('$');line=m[2];labels.add(name)
            if name in b: raise ValueError((path,name))
            b[name]={'line':i,'ops':[],'directives':0}
        else:
            line=re.sub(r'^%[^:]+:\s*','',line)
        if name is None or not line:continue
        if line.startswith('.'):
            if line.split()[0].lower() in ('.word','.byte','.long','.space','.ascii','.asciz'):b[name]['directives']+=1
            continue
        m=re.match(r'^([A-Za-z][A-Za-z0-9]*)\b',line)
        if m:b[name]['ops'].append(m[1].lower())
    return b
rows=[]
for r in classification['rows']:
    if r['classification']!='pass_pending_equivalence_review':continue
    cell=r['cell'];krow=kr[cell];grow=gr[cell];kd=kp.parent/cell;gd=gp.parent/cell;ks=kd/'unit.s';gs=gd/'oracle.s'
    assert sha(kd/'oracle.dobj')==krow['object_sha256'] and sha(gd/'oracle.dobj')==new_rows[cell]['object_sha256']
    assert sha(ks)==krow['assembly_sha256'] and sha(kd/'oracle.c')==grow['source_sha256']
    # GCC object identity is authoritative even when assembly spelling differs.
    a,b=blocks(gs),blocks(ks);matches=[]
    for n in sorted(set(a)&set(b)):
        x,y=a[n],b[n]
        if not x['ops'] or not y['ops']:continue
        # Embedded data tables can occur inside the function span.
        # Count only mnemonic lines and retain directive counts separately.
        X,Y=collections.Counter(x['ops']),collections.Counter(y['ops'])
        matches.append(dict(label=n,gcc_line=x['line'],kcc_line=y['line'],gcc_instructions=len(x['ops']),kcc_instructions=len(y['ops']),delta=len(x['ops'])-len(y['ops']),gcc_directives=x['directives'],kcc_directives=y['directives'],opcode_delta={o:X[o]-Y[o] for o in sorted(X.keys()|Y.keys()) if X[o]!=Y[o]}))
    rows.append(dict(cell=cell,test=r['test'],arch=r['arch'],gcc_asm_sha256=sha(gs),kcc_asm_sha256=sha(ks),gcc_asm=str(gs),kcc_asm=str(ks),source_sha256=grow['source_sha256'],matches=matches,gcc_unmatched=sorted(n for n in set(a)-set(b) if a[n]['ops']),kcc_unmatched=sorted(n for n in set(b)-set(a) if b[n]['ops'])))
assert len(rows)==80
report=dict(schema='gcc-pdp6-phase-h-kcc-assembly-inventory-v1037',parent_sha256=sha(M/'PDP6-GCC-PHASE-H-KCC-COMPATIBILITY-20261209-V665.json'),gcc_matrix_sha256=sha(gp),rows=rows,summary=dict(cells=len(rows),label_pairs=sum(len(r['matches']) for r in rows),kcc_shorter=sum(m['delta']>0 for r in rows for m in r['matches']),equal=sum(m['delta']==0 for r in rows for m in r['matches']),gcc_shorter=sum(m['delta']<0 for r in rows for m in r['matches'])),limitations=['Textual instruction-line counts, not actual target word or time costs.','Matching label spelling is not proof of function equivalence; compiler clones, inlined code and unmatched labels not compared.','Layout equivalence of remaining candidate workloads still open.'])
outpath.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(report['summary']);
for r,m in sorted(((r,m) for r in rows if r['arch']=='pdp6' for m in r['matches']),key=lambda z:z[1]['delta'],reverse=True)[:35]:print(r['test'],m['label'],m['gcc_instructions'],m['kcc_instructions'],m['delta'])
