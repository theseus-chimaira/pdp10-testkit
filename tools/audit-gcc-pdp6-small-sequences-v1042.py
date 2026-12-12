#!/usr/bin/env python3
"""Locate short operand-matched GCC sequences, statically."""
import collections,hashlib,json,re,sys
from pathlib import Path
x=Path(sys.argv[1]); f=x/'matrix-v1031/report.json'; h=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest(); d=json.loads(f.read_text()); rows=[]
# Match the exact current output template, not arbitrary aliasing code.
# Fifteen IBP instructions between consecutive DPB/LDB operations are
# candidates for fusion; never combine across a label, call or branch.
def instructions(p):
 for n,raw in enumerate(p.read_text().splitlines(),1):
  a=raw.split(';',1)[0].strip().lower().replace('\t',' ')
  if not a:continue
  if ':' in a or a.startswith('.'):
   yield (n,'|','');continue
  a=a.split(None,1)
  yield (n,a[0],re.sub(r'\s+','',a[1]) if len(a)>1 else '')
# Detect exact operand relations for small idioms.  These are leads,
# not safe rewrite rules: liveness, EA aliases, skips and policy still
# have to be checked using existing RTL machinery.
def octal(x):
 try:return int(x,8)
 except ValueError:return None

def args(z):return z[2].split(',')

def could_skip(op):
 return op.startswith(('ca','cam','skip','tr','tl','td','ts','aos','sos')) and (op.startswith(('ca','skip')) or op[-1:] in ('e','n','a','l','g'))

for r in d['rows']:
 p=f.parent/r['cell']/'oracle.s';assert h(p)==r['assembly_sha256'];a=list(instructions(p));hits=[]
 for i in range(len(a)-1):
  l,op,arg=a[i];_,op2,arg2=a[i+1];v=args(a[i]);u=args(a[i+1]);v3=args(a[i+2]) if i+2<len(a) else [];op3=a[i+2][1] if i+2<len(a) else '';names=[]
  if op=='|' or op2=='|' or len(v)<1 or len(u)<1:continue
  # Separate candidate windows that follow a potential skip.
  skip=i>0 and could_skip(a[i-1][1])
  if len(v)==len(u)==2:
   if v[0]==u[0]:
    n=octal(u[1]);m=octal(v[1]);
    if op=='move' and op2 in ('lsh','ash') and n==-18:names.append('move_right_half_shift')
    if op=='move' and op2=='lsh' and n==18:names.append('move_left_half_shift')
    if op=='move' and ((op2 in ('andi','tlz') and n==262143) or (op2=='trz' and n==262143)):names.append('move_half_mask')
    if op=='lsh' and m is not None and -35<=m<=-18 and op2=='andi' and n is not None and n&((1<<(36+m))-1)==(1<<(36+m))-1:names.append('redundant_post_shift_mask')
    if op=='movei' and m==0 and op2=='movem':names.append('zero_and_store')
    if op=='movei' and m is not None and op2=='movn' and u[1]==v[0]:names.append('immediate_negate')
    if op in ('addi','subi') and m==1 and op2 in ('jumpe','jumpn','jumpl','jumple','jumpg','jumpge'):names.append('increment_decrement_branch')
    if op in ('add','ior','and','xor','sub') and op2=='movem' and v[1]==u[1]:names.append('both_destination')
    if op=='move' and op2.startswith('cai') and n is not None:names.append('copy_before_immediate_compare')
    if op in ('addi','subi') and m is not None and op2.startswith('cai') and n is not None:names.append('offset_before_compare')
   if op=='movei' and octal(v[1]) is not None and op2.startswith('cam') and u[1]==v[0]:names.append('literal_register_compare')
   if op=='move' and op2 in ('addi','subi') and octal(u[1])==1 and op3=='movem' and len(v3)==2 and v[0]==u[0]==v3[0] and v[1]==v3[1]:names.append('memory_increment_decrement')
  if op=='setz' and op2=='setz' and v[0]!=u[0]:names.append('zero_two_accumulators')
  for n in names:hits.append(dict(kind=n,line=l,possible_preceding_skip=skip,sequence=[z[1]+' '+z[2] for z in a[i:i+(3 if n=='memory_increment_decrement' else 2)]]))
 rows.append(dict(cell=r['cell'],sha256=h(p),hits=hits))
summary={}
for level in ('O0','O1','O2','Os'):
 v=[r for r in rows if '-'+level+'-' in r['cell'] or r['cell'].endswith('-'+level)];assert len(v)==256;summary[level]=dict(collections.Counter(z['kind'] for r in v for z in r['hits']))
report=dict(schema='gcc-pdp6-small-sequence-leads-v1042',input_sha256=h(f),rows=rows,summary=summary,limitations=['Exact operand-text adjacency only, not RTL liveness/EA or condition-code proof. Potential preceding skips tagged, not eliminated. Counts are not achievable savings.'])
p=x/'small-sequence-inventory-v1042.json';assert not p.exists();p.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(summary);print('hash',h(p))
