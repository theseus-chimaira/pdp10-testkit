#!/usr/bin/env python3
"""Static KCC/GCC opportunity inventory; not a semantic acceptance gate."""
import collections as C, hashlib, json, re, sys
from pathlib import Path
x,q,w=map(Path,sys.argv[1:]); kit=Path.home()/'git/pdp10-testkit'; M=kit/'manifests'; sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
i=x/'inventory-v1037.json'; inv=json.loads(i.read_text()); k=q/'kcc-v994/report.json'; g=x/'matrix-v1031/report.json'; candidate=w/'matrix-v1023/report.json'; kg={r['cell']:r for r in json.loads(k.read_text())['rows']}; gg={r['cell']:r for r in json.loads(g.read_text())['rows']}; cg={r['cell']:r for r in json.loads(candidate.read_text())['rows']}; assert len(kg)==80 and len(gg)==len(cg)==1024
# All mnemonic lines in .text, partitioned by public/static source labels;
# internal labels and directives terminate a local window. Skip instructions
# remain in order. Never interpret a mnemonic window as a semantic match.
def parse(p):
 spans={}; text=False; name=None; block=[]
 for n,raw in enumerate(Path(p).read_text().splitlines(),1):
  line=raw.split(';',1)[0].strip()
  if not line:continue
  if line.startswith(('.text','.data','.bss','.section')):text=line=='.text';name=None;block=[];continue
  if not text:continue
  m=re.match(r'^([A-Za-z_$%][\w$%]*):\s*(.*)$',line)
  if m:
   lab,line=m.groups();block=[]
   if not lab.startswith('%'):
    name=lab.removeprefix('$');assert name not in spans,(p,name);spans[name]=[]
   if name is not None:spans[name].append(block)
  if name is None or not line:continue
  if line.startswith('.'):
   if block:block=[];spans[name].append(block)
   continue
  m=re.match(r'^([A-Za-z][A-Za-z0-9]*)\b\s*(.*)$',line)
  if m:
   if not spans[name]:spans[name].append(block)
   block.append((n,m[1].lower(),m[2].lower().replace(' ', '').replace('\t','')))
 return spans

def seqs(blocks,n):
 return [(tuple(x[1] for x in b[j:j+n]),b[j][0]) for b in blocks for j in range(len(b)-n+1)]
def count(b):return sum(map(len,b))
def flat(b):return [z for s in b for z in s]
# Named candidate instruction idioms; operand checks distinguish a few
# meaningful local roles. All raw windows, including less familiar idioms,
# are also recorded below. A lack of identical mnemonics is only a lead.
patterns={
 'byte_advance_load':('ibp','ldb'), 'byte_advance_store':('ibp','dpb'), 'byte_load_and_advance':('ildb',), 'byte_store_and_advance':('idpb',),
 'copy_mask':('move','andi'),'copy_left_mask':('move','tlz'),'copy_left_insert':('move','hrli'),'copy_add':('move','add'), 'copy_shift':('move','lsh'),
 'carrier_advance_merge':('hllz','ibp','add','hll'), 'carrier_advance':('hllz','ibp'), 'skip_or':('trne','tdoa','andi'), 'sign_xor_compare':('tlc','camge'),
 'zero_both':('setzb',), 'ones_both':('setob',), 'move_and_skip':('skipa',),'move_skip_nonzero':('skipn',),'increment_memory':('aos',),'decrement_test':('soje',),'increment_jump':('aoja',),'decrement_jump':('sojn',),
 'or_both':('iorb',),'add_both':('addb',),'negated_immediate':('movni',),'absolute_value':('movm',),'multiply_immediate':('imuli',),'divide_integer':('idiv',),'copy_left_zero':('hllz',),'copy_right_zero':('hrrz',), 'load_address':('movei',),'set_all_ones':('seto',),'set_negative':('hrroi',),'conditional_complement':('tdza',), 'test_modify_left':('tlca',), 'test_modify_right':('trza',)}
rows=[]; windows={}; totals=C.Counter(); issues=C.defaultdict(list); agg=C.defaultdict(C.Counter); stack=[]
for r in inv['rows']:
 cell=r['cell']; kr=kg[cell]; kp=Path(r['kcc_asm']);assert sha(kp)==kr['assembly_sha256'] and sha(kp.parent/'oracle.dobj')==kr['object_sha256']; K=parse(kp)
 for level in ('O1','O2','Os','V1023-O1'):
  cv=cell if level=='V1023-O1' else cell.replace('-O1-','-'+level+'-'); m=cg[cv] if level=='V1023-O1' else gg[cv]; gp=(candidate if level=='V1023-O1' else g).parent/cv/'oracle.s';assert sha(gp)==m['assembly_sha256'] and sha(gp.parent/'oracle.dobj')==m['object_sha256']; G=parse(gp); labels=sorted(set(G)&set(K)); a=dict(cell=cell,level=level,test=r['test'],arch=r['arch'],gcc_asm=str(gp),kcc_asm=str(kp),gcc_sha256=sha(gp),kcc_sha256=sha(kp),gcc_unmatched=sorted(set(G)-set(K)),kcc_unmatched=sorted(set(K)-set(G)),spans=[],gcc_stack=m['stack_peak'],kcc_stack=kr['stack_peak'])
  totals[level,'cells']+=1
  for label in labels:
   gb,kb=G[label],K[label];ng,nk=count(gb),count(kb)
   if not ng or not nk:continue
   totals[level,'spans']+=1;totals[level,'gcc_shorter' if ng<nk else 'kcc_shorter' if ng>nk else 'equal']+=1
   s=dict(label=label,gcc_lines=ng,kcc_lines=nk,delta=ng-nk,gcc_first=flat(gb)[0][0],kcc_first=flat(kb)[0][0],patterns={})
   for name,pat in patterns.items():
    n=len(pat);gm=[line for seq,line in seqs(gb,n) if seq==pat];km=[line for seq,line in seqs(kb,n) if seq==pat]
    if gm or km:s['patterns'][name]=dict(gcc=gm,kcc=km);agg[level,name]['gcc']+=len(gm);agg[level,name]['kcc']+=len(km)
   for length in range(1,7):
    gc=C.Counter(a for a,_ in seqs(gb,length));ks=seqs(kb,length);kc=C.Counter(a for a,_ in ks)
    totals[level,'gcc_windows']+=sum(gc.values());totals[level,'kcc_windows']+=sum(kc.values())
    for pat,n in kc.items():
     # Store each KCC-local pattern not present in the corresponding GCC
     # label span, even where GCC wins the whole-function comparison.
     if pat not in gc:
      key=(level,pat); v=windows.setdefault(key,dict(occurrences=0,spans=0,first=[],families=set(),gcc_shorter_spans=0));v['occurrences']+=n;v['spans']+=1;v['families'].add(r['test']);v['gcc_shorter_spans']+=ng<n
      if len(v['first'])<4:v['first'].append(dict(cell=cell,label=label,line=next(l for t,l in ks if t==pat),gcc_delta=ng-nk))
   a['spans'].append(s)
  rows.append(a)
summary={l:{k:v for (level,k),v in totals.items() if level==l} for l in ('O1','O2','Os','V1023-O1')}; ws=[dict(level=l,pattern=list(p),**dict(v,families=sorted(v['families']))) for (l,p),v in sorted(windows.items())]; report=dict(schema='gcc-pdp6-kcc-local-sequence-inventory-v1039',inputs={str(p):sha(p) for p in (i,k,g,candidate)},summary=summary,patterns={l:{n:dict(c) for (a,n),c in agg.items() if a==l} for l in summary},rows=rows,missing_local_windows=ws,limitations=['Static mnemonic windows 1..6 inside source-label spans and straight text runs (internal labels split runs). No equivalence inferred.','Object hashes and assembly hashes checked; no function word counts inferred from text. Macros/literals, inlining, ABI, layout, helper bodies and semantic differences need independent review.','Scope is all 80 comparable native71 workload/profile pairs, optimized GCC levels plus V1023 O1. Other KCC workloads are not qualified.'])
p=x/'sequence-inventory-v1039.json';assert not p.exists();p.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('summary',summary);print('missing local pattern keys',C.Counter(v['level'] for v in ws));print('patterns O1',report['patterns']['O1']);print('file',p,sha(p),p.stat().st_size)
