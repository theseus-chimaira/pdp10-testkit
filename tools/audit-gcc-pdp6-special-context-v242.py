#!/usr/bin/env python3
"""Selected actual special MOVE/EXCH and integer multiply/divide templates.

Use the current generated template table, independently encode each word,
validate operand predicates and selected constraints, resolve literal pools,
then measure successful signed arithmetic and word-transfer contexts.
No claim of general RTL recognition, exceptional arithmetic or all flags.
"""
import argparse
from collections import Counter, defaultdict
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
PARENT=M/'PDP6-GCC-REBIND-FINAL-20261206-V241.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-special-v232.py'))
E=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'))
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
sha,load,require=V['sha'],V['load'],V['require']
WORD,HALF,VALUES=V['WORD'],V['HALF'],V['VALUES']
SIGN=1<<35
SMALL=(0,1,-1,3,-3,17,-17,127,-127,511,-511)
CODES=(116,119,120,168,169,170,171,172,174,184,185)
FIXED=M/'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv'


def cases_for(p):
    op=int(p['sequence'][0]['encodings'][0]['opcode'],8);code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]);ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'}
    cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()};guard='TARGET_71BIT' if code in (172,184,185) else 'halfword-pair' if code==116 else ''
    def reg(n,a):return ('reg',ops[n]['mode'],a)
    def mem(n,x,y):return ('mem',ops[n]['mode'],x,y)
    def con(k):return ('const','VOID',k)
    def make(d,ac,x,y,lit,kind):
        for n,c in cons.items():
            if c.isdecimal():
                v=d[int(c)];d[n]=(v[0],ops[n]['mode'],*v[2:])
        require(set(d)==set(ops),'operand domain '+p['id'])
        for n,c in cons.items():
            v=d[n];require(c not in ('r','x') or v[0]=='reg','register constraint');require(c!='m' or v[0]=='mem','memory constraint');require(c!='rm' or v[0] in ('reg','mem'),'rm constraint');require(c!='x' or v[2]!=0,'AC0 index')
        return dict(id=p['id'],code=code,alt=alt,op=op,ac=ac,x=x,y=y&HALF,literal=lit,kind=kind,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints=cons,modes={n:o['mode'] for n,o in ops.items()},guard=guard,word=(op<<27)|(ac<<23)|(x<<18)|(y&HALF))
    for ac in (1,4,11):
        if code==116:
            for hi,lo in ((0,0),(1,HALF),(HALF,1),(0o400000,0o123456),(0o123456,0o654321)):
                yield make({0:reg(0,ac),1:con(hi),2:con(lo)},ac,0,0,(hi<<18)|lo,'halfword-literal')
            continue
        if code in (168,169):
            for x in sorted({ac,1,7,14}):
                for y in ((0,1,HALF,0o400000) if code==169 else (0,)):
                    d={0:reg(0,ac),1:reg(1,x)}
                    if code==169:d[2]=con(y)
                    yield make(d,ac,x,y,None,'indexed-immediate')
            continue
        left,right=(2,0) if code==119 and alt==1 else (1,0) if code in (120,170,171,185) else (0,2)
        base={left:reg(left,ac)};c=cons[right]
        if c=='I':
            for y in (1,3,17,0o400000,HALF):yield make(dict(base)|{right:con(y)},ac,0,y,None,'immediate')
        elif c=='i':
            for k in (1,-1,262145,-262145,0o123456701234):yield make(dict(base)|{right:con(k)},ac,0,0,k&WORD,'literal')
        else:
            if 'r' in c and code!=185:
                for e in sorted({ac,ac+1,7,14}):
                    if op in (0o234,0o236) and e==ac:continue
                    yield make(dict(base)|{right:reg(right,e)},ac,0,e,None,'register')
            if 'm' in c:
                for e in (3,0o1200,0o37777):
                    if op in (0o234,0o236) and e==ac:continue
                    yield make(dict(base)|{right:mem(right,0,e)},ac,0,e,None,'memory-direct')
                # Disjoint address registers for the pair arithmetic
                # domain. Exchange and MOVS also exercise AC aliases.
                for x in sorted({1,7,14,ac}):
                    if op in (0o224,0o234,0o236) and x in (ac,ac+1):continue
                    for y in (-1,0,1):yield make(dict(base)|{right:mem(right,x,y)},ac,x,y,None,'memory-indexed')


def gdb_script(cases,bits,arch):
    s=V['gdb_script'](cases,bits,arch);old="    elif guard and 'pdp10_const_ok_for_letter_p' not in guard:raise RuntimeError('unknown guard '+guard)";require(old in s,'guard hook')
    s=s.replace(old,"""    elif guard=='halfword-pair':
        for n in (1,2):
            if not int(val('(int)pdp10_halfword_constant_v139($ops[%d],0)'%n)) or not int(val('(int)address_operand($ops[%d],SImode)'%n)):raise RuntimeError('halfword guard')
    elif guard=='TARGET_71BIT':
        if not int(val('target_flags')) & 0x8000:raise RuntimeError('71-bit profile flag')
    elif guard:raise RuntimeError('unknown guard '+guard)""")
    # Check the actual profile bit, and build the otherwise unprinted
    # match_operator operand with both accepted rotation operators.
    s=s.replace('for i,c in enumerate(cases):', 'if bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nfor i,c in enumerate(cases):')
    s=s.replace("    guard=c['guard']", """    if c['code']==119:
        for name in ('ROTATE','ROTATERT'):
            op=val('gen_rtx_fmt_ee(%s,SImode,$ops[2],gen_rtx_CONST_INT(VOIDmode,18))'%name)
            gdb.set_convenience_variable('rotate',op)
            if not int(val('(int)pdp10_rotate_operator($rotate,SImode)')):raise RuntimeError('MOVS operator')
        gdb.execute('set $ops[1]=$rotate')
    guard=c['guard']""")
    return s


def arith(c,word,k):
    op,ac,x=c['op'],c['ac'],c['x'];y=word&HALF;low=ac+1;imm=op&3==1;divide=op>=0o230
    h=SMALL[k%len(SMALL)]&WORD;l=VALUES[(k+2)%len(VALUES)];index=0;ea=y
    b=SMALL[(k+3)%len(SMALL)]&WORD
    if x:
        if imm:index=h if x==ac else VALUES[k%len(VALUES)];ea=(y+index)&HALF
        else:
            ea=(3,ac,low,7,0o1200,0o37777)[k%6]
            if divide and ea==ac:ea=0o1200
            # Avoid the PC and operand/index physical alias ambiguity.
            if ea==x:ea=0o1200
            index=((ea-y)&HALF)|(VALUES[(k+1)%len(VALUES)]&~HALF)
            if x==ac:h=index
            if x==low:l=index
    if imm:b=ea
    elif c['literal'] is not None:b=c['literal']
    elif ea==ac:b=h
    elif ea==low:l=b
    if divide:
        if not b:b=1
        if imm and b!=ea:return None
        q=SMALL[k%len(SMALL)];bv=D['signed'](b);n=q*bv;r=(abs(k)%abs(bv))*(-1 if n<0 else 1);n+=r
        if ea==low and not imm:n=bv;q=1;r=0
        h,l=D['pair'](n);q&=WORD;r&=WORD
        if not imm and ea==low and l!=b:return None
    else:
        if D['signed'](h)==-SIGN:return None
        prod=D['signed'](h)*D['signed'](b)
        if op in (0o221,0o223):
            if not -SIGN<=prod<SIGN:return None
            q,r=prod&WORD,l
        else:q,r=D['pair'](prod)
    if not imm and ea==x and x and b!=index:return None
    if x==ac and x and h!=index:return None
    if x==low and x and l!=index:return None
    if not imm and ea==ac and b!=h:return None
    if not imm and ea==low and b!=l:return None
    _,t,mem=E['address_ticks']([(y,index if x else None,False)])
    if op in (0o223,0o236):base=S['muldiv_base'](op,ea,t,mem)
    else:
        cls='immediate' if imm else 'ac' if ea<16 else 'core';base=FIXED_TICKS[op,cls]+t-3150
        if cls=='core':
            pre=960 if divide else 480;base=FIXED_TICKS[op,cls]+max(t+pre+50,mem.ready)-max(3150+pre+50,mem.ready)
    if divide:
        oq,orr,extra=D['division'](h,l,b,True,E['transfer'].carry_extra);require((oq,orr)==(q,r),'independent division result')
    else:extra=D['booth'](h,b,E['transfer'].carry_extra)
    return (op,ac,x,0,y,ea,0,base,h,l,b,index,q,r),base+extra


FIXED_TICKS={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(FIXED.open(),delimiter='\t') if r['address_form']=='0'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='4bc75a90fe0f6c27c366b54a9b50a542c7cbac9306bae23d4b5dc0df45010a89','parent');root=ROOT.parent
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source '+n)
    require(sha(FIXED)=='af6dd6df2cf9fd5401cc9ecff835420ce68b05ee0917d2bd4911a2ab68a0dda9','fixed price model');lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';ccsha=sha(cc1);require(ccsha==prior['driver_selection']['cc1']==sha(a.build_gcc/'cc1'),'compiler')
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
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==15,'template domain');md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V240.json');defs={r['id']:r for r in md['definitions']};groups=[]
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
    joins=defaultdict(list);vectors=defaultdict(list);expected=defaultdict(dict);model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    for (name,_,_,cs),r in zip(groups,profiles):
        for c,word in zip(cs,r.pop('resolved')):
            op=c['op'];kind='muldiv' if 0o220<=op<=0o237 else 'word';first=len(vectors[kind]);samples=[]
            for k in range(16):
                if kind=='muldiv':
                    q=arith(c,word,k)
                    if q is None:continue
                    v,t=q
                else:
                    v=V['vector'](c,word,k);_,ac,x,ind,y,ea,ptr,av,bv,index=v;t=model['word_ticks'](op,ac,av,bv,[(y,index if x else None,False)])
                expected[kind][len(vectors[kind])]=(op,0,t);vectors[kind].append(v)
            require(len(vectors[kind])>first,'no successful sample '+c['id']+' '+str(c));joins[c['id']].append(dict(profile=name,kind=c['kind'],sample_family=kind,word='%012o'%word,first=first,last=len(vectors[kind])-1))
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources={**load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')['source_sha256'],**load(M/'PDP6-GCC-STATIC-SPECIAL-20261206-V232.json')['source_sha256']};reports={}
    for kind,srcname in (('word','test-aap-price-static-exchange-v242.c'),('muldiv','test-aap-price-static-muldiv-v242.c')):
        src=ROOT/'misc/compat'/srcname;sources[str(src.relative_to(root))]=sha(src);d=w/kind;d.mkdir();vec=d/'vectors.tsv';data=d/'samples.tsv';exe=d/'probe';log=d/'probe.log'
        fmt=('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n' if kind=='word' else S['FORMATS']['muldiv']+'\n')
        with vec.open('x') as out:
            for k,v in enumerate(vectors[kind]):out.write(fmt%((k,)+v))
        subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
        for f in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=180)
        require(sha(data)==sha(d/'repeat.tsv'),'sample repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'))
        def check(rs):
            remain=dict(expected[kind])
            for r in rs:
                key=int(r['parameter']);got=(int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks']));require(remain.pop(key,None)==got,'sample mismatch '+kind+' '+str(key)+' '+str(got))
            require(not remain,'missing samples')
        check(rows)
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad)
            except ValueError:pass
            else:raise ValueError('negative accepted')
        reports[kind]=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),negative_controls=3,repeat_identical=True);print('PASS',kind,len(rows),'exact intervals',flush=True)
    sources[str(Path(__file__).relative_to(root))]=sha(Path(__file__));end=bind()
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source drift '+n)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    require(set(joins)=={p['id'] for p in paths},'path domain');result=dict(schema='gcc-pdp6-special-context-v242',parent_sha256=sha(PARENT),cc1_sha256=ccsha,source_sha256=sources,measurement_source_drift=drift,retained_source_drift=end,profiles=profiles,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status'],cases=joins[p['id']]) for p in paths],reports=reports,printer_cases=sum(r['cases'] for r in profiles),samples=sum(r['samples'] for r in reports.values()),scope='Selected actual template printer operands; MOVS ROTATE/ROTATERT operator predicates checked, not full recognition, numeric halfword literals, direct/indexed operands and selected successful signed canonical arithmetic. Not flags, arbitrary values or general RTL recognition/reachability.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 15 special templates;',result['printer_cases'],'printer words;',result['samples'],'intervals',flush=True)

if __name__=='__main__':main()
