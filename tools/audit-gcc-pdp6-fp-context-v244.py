#!/usr/bin/env python3
"""Selected rounded PDP-6 floating-point templates.

Use the current generated template table, independently encode each word,
validate operand predicates and selected constraints, resolve literal pools,
then measure normalized floating arithmetic and writeback contexts.
No claim of general RTL recognition, exceptional arithmetic or all flags.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-MASK-FINAL-20261206-V243.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
sha,load,require=V['sha'],V['load'],V['require']
WORD,HALF,VALUES=V['WORD'],V['HALF'],V['VALUES']
CODES=(308,309,310,313,314,322,323,324,327,328)


def cases_for(p):
    op=int(p['sequence'][0]['encodings'][0]['opcode'],8);code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]);ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'}
    cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()}
    def reg(n,a):return ('reg',ops[n]['mode'],a)
    def mem(n,x,y):return ('mem',ops[n]['mode'],x,y)
    def make(d,ac,x,y,kind,lit=None):
        for n,c in cons.items():
            if c.isdecimal():
                v=d[int(c)];d[n]=(v[0],ops[n]['mode'],*v[2:])
        require(set(d)==set(ops),'operand domain '+p['id'])
        for n,c in cons.items():
            v=d[n];require(c!='r' or v[0]=='reg','register constraint');require(c!='m' or v[0]=='mem','memory constraint');require(c!='rm' or v[0] in ('reg','mem'),'rm constraint');require(c!='F' or v[0]=='float','F constraint')
        return dict(id=p['id'],code=code,alt=alt,op=op,ac=ac,x=x,y=y&HALF,literal=lit,kind=kind,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints=cons,modes={n:o['mode'] for n,o in ops.items()},guard='',word=(op<<27)|(ac<<23)|(x<<18)|(y&HALF))
    for ac in (1,4,11):
        if op&3==0:
            if alt==1:
                for n in (1,2):yield make({0:reg(0,ac),2:('float','SF',n)},ac,0,0,'literal',((128+n)<<27)|(1<<26))
                continue
            for e in sorted({ac,ac+1,7,14}):yield make({0:reg(0,ac),2:reg(2,e)},ac,0,e,'register')
            left,right=0,2
        else:left,right=(2,0) if code in (308,322) else (1,0)
        for e in (3,0o1200,0o37777):yield make({left:reg(left,ac),right:mem(right,0,e)},ac,0,e,'memory-direct')
        for x in sorted({ac,1,7,14}):
            for y in (-1,0,1):yield make({left:reg(left,ac),right:mem(right,x,y)},ac,x,y,'memory-indexed')


def gdb_script(cases,bits,arch):
    s=V['gdb_script'](cases,bits,arch)
    needle="    elif typ=='zero':v=val('const_tiny_rtx[0][%smode]'%mode)"
    require(needle in s,'float constructor hook')
    s=s.replace(needle,needle+"\n    elif typ=='float':v=val('const_tiny_rtx[%d][SFmode]'%args[0])")
    s=s.replace("        letter=c['constraints'][n]", "        letter=c['constraints'][n]\n        if letter=='F' and (str(v['code'])!='CONST_DOUBLE' or str(v['mode'])!='SFmode'):raise RuntimeError('F constant RTL')")
    s=s.replace('for i,c in enumerate(cases):','if bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nfor i,c in enumerate(cases):')
    return s


F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-join-v227.py'))
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-special-v232.py'))


def vectors_for(c,word):
    op,ac,x=c['op'],c['ac'],c['x'];y=word&HALF
    # Nonexceptional normalized values, all signs, near cancellation,
    # equal/unequal exponents; bounded sample of existing oracle domain.
    pairs=[]
    for k in range(32):
        a=F['word'](128+(k%5)-2,(1<<26)+(k*12345)%((1<<26)-1),k&1)
        b=F['word'](128+((k//4)%5)-2,(1<<26)+((k+1)*76543)%((1<<26)-1),k&2)
        pairs.append((a,b))
    for k,(a,b) in enumerate(pairs):
        ea=y;index=0
        if x:
            if x==ac:
                index=a;ea=(y+index)&HALF
                if ea>=0o40000 or ea in (0o1000,0o1001):continue
            else:
                ea=(3,ac,x,0o1200,0o37777)[k%5];index=((ea-y)&HALF)|(VALUES[(k+1)%len(VALUES)]&~HALF)
                if ea==x:
                    index=b;ea=(y+index)&HALF
                    if ea!=x:continue
        if c['literal'] is not None:b=c['literal']
        elif ea==ac:b=a
        elif x and ea==x:b=index
        tail=(521 if op&3==0 else 1) if op<0o160 else (6371 if op&3==0 else 5851) if op<0o170 else (6071 if op&3==0 else 5551)
        yield (op,ac,x,0,y,ea,0,a,b,index,tail)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='c88fad139446212d1b9ebcea4ce90ae49a3c0db831945c8933334459a671c1c0','parent');root=ROOT.parent
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    # Bind both earlier normalized FP timing proofs, not just their code.
    ancestry={}
    for tag,h in (('FLOATING-JOIN-FINAL-20261206-V227','5a345c697a1e63c2a11addd21d6e7ddf3476f6dfec6c65808725e74da7941ce7'),('STATIC-SPECIAL-FINAL-20261206-V232','fdaeba86c17402d6622b1e0aa39731937349efbd0c9fc0925fa7a1484f516279')):
        f=M/('PDP6-GCC-'+tag+'.json');require(sha(f)==h,'historical FP proof');ancestry[f.name]=h
        for n,h in load(f)['manifests'].items():require(sha(M/n)==h,'historical evidence '+n);ancestry[n]=h
    f=M/'PDP6-PRICE-FP166-MODEL-20261203-V1.tsv';require(sha(f)=='e9a6deb77bd6fa64b16da62638b17d2571a70a1a1085e405ec1a1a8ab4ec849f','FP fixed model');ancestry[f.name]=sha(f)
    require(F['tail_table']()=={0o144:521,0o154:521,0o164:6371,0o174:6071},'FP tail derivation')
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';ccsha=sha(cc1);require(ccsha==prior['driver_selection']['cc1']==sha(a.build_gcc/'cc1'),'compiler')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(root/n)
            if c==h:continue
            d=prior['retained_source_drift'].get(n)
            if d is None and n in ('das/DAS.SIXMD','das/das_native_runtime.h'):d=dict(snapshot=str(Path.home()/'tmp/gcc-provenance-v229.3gdTz2aU/das-v8-preview-v229'/Path(n).name),retained_sha256=h)
            require(d is not None and d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        require(sha(cc1)==ccsha and not (a.prefix/'bin/kcc').exists(),'compiler isolation');return drift
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==18,'template domain');md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V240.json');defs={r['id']:r for r in md['definitions']};groups=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            profile='%s-%d-tunedefault-nonsize'%('base' if arch=='base' else '166',bits);cs=[]
            for p in paths:
                d=defs[p['definition']];require(d['sha256']==p['definition_sha256'],'definition identity');
                if d['profiles'][profile]=='excluded':continue
                cs.extend(cases_for(p))
            groups.append(('%s-%d'%(arch,bits),bits,arch,cs))
    def printerjob(g):
        name,bits,arch,cs=g;d=w/name;d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'printer.gdb').write_text(gdb_script(cs,bits,arch));subprocess.run([cc1,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
        with (d/'gdb.log').open('wb') as f:subprocess.run([shutil.which('gdb'),'-nx','-batch','-x','printer.gdb',cc1],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=300)
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(cs) in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer completeness '+name);s=d/'assembled.s';s.write_text('.text\n'+(d/'printer.s').read_text());o=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',o,s],check=True,timeout=60);obj=O['object_data'](O['words'](o));text=obj['text'];require(not obj['data'] and not obj['bss'],'unexpected sections');rel={r[3]:r for r in obj['relocs']};require(len(rel)==len(obj['relocs']),'duplicate relocation');used=set();words=[]
        for i,c in enumerate(cs):
            require(text[i]==c['word'],'encoded word %s %d %s: %012o != %012o'%(name,i,c['id'],text[i],c['word']))
            if c['literal'] is not None:
                sec,typ,target,off,sym,add=rel.pop(i);require((sec,typ,target,sym)==(1,1,1,0) and len(cs)<=add<len(text) and text[add]==c['literal'],'literal relocation/value');used.add(add);words.append(text[i]|(0o2000+add))
            else:require(i not in rel,'unexpected relocation');words.append(text[i])
        require(not rel and used==set(range(len(cs),len(text))) and 0o2000+len(text)<0o40000,'pool extent');print('PASS printer',name,len(cs),flush=True);return dict(profile=name,cases=len(cs),literal_words=len(used),literal_relocations=len(obj['relocs']),printer_sha256=sha(d/'printer.s'),object_sha256=sha(o),seed_sha256=sha(d/'seed.s'),gdb_script_sha256=sha(d/'printer.gdb'),resolved=words)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:profiles=list(ex.map(printerjob,groups))
    joins=defaultdict(list);vectors=[]
    for (name,_,_,cs),r in zip(groups,profiles):
        for c,word in zip(cs,r.pop('resolved')):
            first=len(vectors);vectors.extend(vectors_for(c,word));require(len(vectors)>first,'empty context '+str(c));joins[c['id']].append(dict(profile=name,kind=c['kind'],word='%012o'%word,first=first,last=len(vectors)-1))
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=dict(load(M/'PDP6-GCC-STATIC-SPECIAL-20261206-V232.json')['source_sha256']);src=ROOT/'misc/compat/test-aap-price-fp-context-v244.c';sources[str(src.relative_to(root))]=sha(src);vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log';pred=w/'predict';expected=w/'predicted.tsv'
    with vec.open('x') as out:
        for k,v in enumerate(vectors):out.write((S['FORMATS']['fp']+'\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-DFP244_PREDICT_ONLY',src,'-o',pred],check=True)
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for binary,f in ((pred,expected),(exe,data),(exe,w/'repeat.tsv')):
        with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([binary],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
    require(sha(data)==sha(w/'repeat.tsv')==sha(expected),'prediction and repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'));require(len(rows)==len(vectors),'sample count')
    def check(rs):
        require(len(rs)==len(rows),'count');require(all(a==b for a,b in zip(rs,rows)),'sample mismatch')
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:check(bad)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    reports=dict(fp=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),predictor_sha256=sha(pred),negative_controls=3,repeat_identical=True));print('PASS FP',len(rows),'exact intervals',flush=True)
    sources[str(Path(__file__).relative_to(root))]=sha(Path(__file__));end=bind()
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source drift '+n)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    require(set(joins)=={p['id'] for p in paths},'path domain');result=dict(schema='gcc-pdp6-fp-context-v244',parent_sha256=sha(PARENT),cc1_sha256=ccsha,historical_manifest_sha256=ancestry,source_sha256=sources,measurement_source_drift=drift,retained_source_drift=end,profiles=profiles,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status'],cases=joins[p['id']]) for p in paths],reports=reports,printer_cases=sum(r['cases'] for r in profiles),samples=sum(r['samples'] for r in reports.values()),scope='Selected rounded normalized nonzero SF operands and AC/memory/both-result destinations; actual template and literal encodings, not full RTL recognition, exceptions or arbitrary inputs.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 18 FP templates;',result['printer_cases'],'printer words;',result['samples'],'intervals',flush=True)

if __name__=='__main__':main()
