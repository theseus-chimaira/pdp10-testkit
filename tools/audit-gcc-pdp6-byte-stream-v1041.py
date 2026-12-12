#!/usr/bin/env python3
"""Locate specific existing unrolled S=1 bit-stream templates, statically."""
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
for r in d['rows']:
 p=f.parent/r['cell']/'oracle.s';assert h(p)==r['assembly_sha256']; a=list(instructions(p)); hits=[]; carriers=[]
 for i,(line,op,args) in enumerate(a):
  if op=='ibp' and args=='0(017)' and i>1:
   if i+2<len(a) and a[i-1][1]=='dpb' and a[i-1][2].endswith(',0(017)') and a[i+1][1]=='move':
    s=a[i-1][2].split(',')[0];mv=a[i+1][2].split(',');j=i+2
    if a[j][1]=='lsh' and a[j][2].split(',')[0]==s:j+=1
    if len(mv)==2 and mv[0]==s and j<len(a) and a[j][1:] == ('dpb',s+',0(017)'):hits.append(dict(kind='store',ibp_line=line,next_line=a[j][0]))
   if i+2<len(a) and a[i-2][1]=='ldb' and a[i-2][2].endswith(',0(017)') and a[i-1][1]=='ior' and a[i+1][1]=='lsh' and a[i+2][1:] == a[i-2][1:]:
    s=a[i-2][2].split(',')[0];z=a[i-1][2].split(',');
    if len(z)==2 and z[1]==s and a[i+1][2]==z[0]+',1':hits.append(dict(kind='load',ibp_line=line,next_line=a[i+2][0]))
  if op=='hllz' and i+3<len(a) and a[i+1][1]=='ibp':
   s=args.split(',')[0];j=i+1
   while j<len(a) and a[j][1:]==('ibp',s):j+=1
   if j<len(a) and a[j][1]=='move':j+=1
   if j+1<len(a) and a[j][1]=='add' and a[j][2].endswith(','+s) and a[j+1][1:]==('hll',a[j][2]):carriers.append(dict(line=line,steps=sum(a[k][1]=='ibp' for k in range(i+1,j))))
 rows.append(dict(cell=r['cell'],sha256=h(p),stream_fusions=hits,carrier_sequences=carriers))
summary={}
for level in ('O0','O1','O2','Os'):
 v=[r for r in rows if '-'+level+'-' in r['cell'] or r['cell'].endswith('-'+level)];c=collections.Counter(a['kind'] for r in v for a in r['stream_fusions']);summary[level]=dict(cells=len(v),with_stream=sum(bool(r['stream_fusions']) for r in v),possible_store_fusions=c['store'],possible_load_fusions=c['load'],carrier_sequences=sum(len(r['carrier_sequences']) for r in v))
assert sum(v['cells'] for v in summary.values())==1024 and all(v['cells']==256 for v in summary.values())
report=dict(schema='gcc-pdp6-byte-stream-opportunities-v1041',input_sha256=h(f),rows=rows,summary=summary,limitations=['Syntactic opportunity count only; no fusion is performed and no timing/word-size gain has been measured.','Only the exact unrolled output templates with pointer in 0(SP) are counted. Requires proof of pointer update and target transaction equivalence, AC0 aliasing, skip safety, consistent costs and lengths.'])
p=x/'byte-stream-inventory-v1041.json';assert not p.exists();p.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(summary);print('most opportunities',[(r['cell'],len(r['stream_fusions'])) for r in sorted(rows,key=lambda a:len(a['stream_fusions']),reverse=True)[:12]]);print('hash',h(p))
