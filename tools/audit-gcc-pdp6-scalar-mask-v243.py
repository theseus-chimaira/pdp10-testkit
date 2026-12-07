#!/usr/bin/env python3
"""Selected scalar QI word-slot and indexed test-mask templates.

Use the current generated template table, independently encode each word,
validate operand predicates and selected constraints, resolve literal pools,
then measure word-transfer and mask contexts.
No claim of general RTL recognition, SI sign-extension equivalence or all flags.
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
PARENT=M/'PDP6-GCC-SPECIAL-CONTEXT-FINAL-20261206-V242.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
sha,load,require=V['sha'],V['load'],V['require']
WORD,HALF,VALUES=V['WORD'],V['HALF'],V['VALUES']
CODES=(11,13,14,258,259,271,279,429)


def cases_for(p):
    op=int(p['sequence'][0]['encodings'][0]['opcode'],8);code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]);ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'}
    cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()}
    def reg(n,a):return ('reg',ops[n]['mode'],a)
    def mem(n,x,y):return ('mem',ops[n]['mode'],x,y)
    def con(k):return ('const','VOID',k)
    def make(d,ac,x,y,kind,decl=None,flag=None):
        for n,c in cons.items():
            if c.isdecimal():
                v=d[int(c)];d[n]=(v[0],ops[n]['mode'],*v[2:])
        require(set(d)==set(ops),'operand domain '+p['id'])
        for n,c in cons.items():
            v=d[n];require(c not in ('r','x') or v[0]=='reg','register constraint');require(c!='m' or v[0]=='mem','memory constraint');require(c!='rm' or v[0] in ('reg','mem'),'rm constraint');require(c!='x' or v[2]!=0,'AC0 index')
        return dict(id=p['id'],code=code,alt=alt,op=op,ac=ac,x=x,y=y&HALF,literal=None,kind=kind,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints=cons,modes={n:o['mode'] or 'VOID' for n,o in ops.items()},guard='',decl=decl,scalar_flag=flag,word=(op<<27)|(ac<<23)|(x<<18)|(y&HALF))
    for ac in (1,4,11):
        if code in (11,13,14):
            # Declaration identity, offset zero and a promoted scalar
            # word slot. Fallback only for actual frame addresses.
            for decl in ('VAR_DECL','PARM_DECL','RESULT_DECL'):
                for x,y,flag in ((0,3,1),(0,0o1200,1),(0,0o37777,1),(14,-1,1),(15,1,1),(14,0,0),(15,-1,0)):
                    d={0:mem(0,x,y),1:reg(1,ac)}
                    if code!=11:d[2]=con(27)
                    yield make(d,ac,x,y,'scalar-word-slot',(decl,'itk_char',0),flag)
            continue
        if code in (258,259,271,279):
            for x in sorted({ac,1,7,14}):
                for k in ((0,1,0o777,0o400000,HALF) if code!=258 else (0,)):
                    d={0:reg(0,ac),1:reg(1,x)}
                    if code!=258:d[2]=con((k<<18)-(1<<36) if k&0o400000 else k<<18)
                    yield make(d,ac,x,k,'indexed-left-mask')
            continue
        require(code==429,'TSC code')
        for e in sorted({ac,ac+1,7,14}):yield make({0:reg(0,ac),1:reg(1,e)},ac,0,e,'register')
        for e in (3,0o1200,0o37777):yield make({0:reg(0,ac),1:mem(1,0,e)},ac,0,e,'memory-direct')
        for x in sorted({1,7,14,ac}):
            for y in (-1,0,1):yield make({0:reg(0,ac),1:mem(1,x,y)},ac,x,y,'memory-indexed')


def gdb_script(cases,bits,arch):
    s=V['gdb_script'](cases,bits,arch);needle="    guard=c['guard']";require(needle in s,'guard hook')
    s=s.replace("letter in ('I','P')","letter in ('I','P','L')")
    s=s.replace('for i,c in enumerate(cases):','if bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nfor i,c in enumerate(cases):')
    s=s.replace(needle,"""    if c['decl'] is not None:
        decl,typ,offset=c['decl']
        # Do not mutate a cached MEM: construct a new one with the
        # same address for every declaration/guard test.
        gdb.execute('set $m=gen_rtx_MEM(%smode,$ops[0]->fld[0].rtx)'%c['modes'][0])
        gdb.execute('set $d=build_decl(%s,0,integer_types[%s])'%(decl,typ))
        gdb.execute('call set_mem_expr($m,$d)',to_string=True)
        gdb.execute('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))'%offset,to_string=True)
        gdb.execute('call set_mem_align($m,9)',to_string=True)
        gdb.execute('set $m->frame_related=%d'%c['scalar_flag'])
        gdb.execute('set $ops[0]=$m')
        if not int(val('(int)memory_operand($m,%smode)'%c['modes'][0])):raise RuntimeError('scalar MEM predicate')
        pred='pdp10_scalar_qi_word_slot_p' if c['code']==11 else 'pdp10_scalar_mem_p'
        if not int(val('(int)%s($m)'%pred)):raise RuntimeError('scalar guard '+str(c))
        # Negative declarations must not pass the destructive SI guard.
        # For QI, reject nested MEM and anonymous non-scalar MEM.
        if c['code']==11:
            gdb.execute('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,1))',to_string=True)
            if int(val('(int)pdp10_scalar_qi_word_slot_p($m)')):raise RuntimeError('nonzero offset accepted')
            gdb.execute('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,0))',to_string=True)
            gdb.execute('set $bad=build_decl(%s,0,integer_types[itk_int])'%decl)
            gdb.execute('call set_mem_expr($m,$bad)',to_string=True)
            if int(val('(int)pdp10_scalar_qi_word_slot_p($m)')):raise RuntimeError('int slot accepted')
            gdb.execute('call set_mem_expr($m,$d)',to_string=True)
        else:
            gdb.execute('set $nested=gen_rtx_MEM(QImode,$m)')
            gdb.execute('set $nested->frame_related=1')
            if int(val('(int)pdp10_scalar_mem_p($nested)')):raise RuntimeError('nested scalar accepted')
            gdb.execute('set $anon=gen_rtx_MEM(QImode,gen_rtx_CONST_INT(VOIDmode,1024))')
            gdb.execute('set $anon->frame_related=0')
            if int(val('(int)pdp10_scalar_mem_p($anon)')):raise RuntimeError('anonymous scalar accepted')
        if not int(val('(int)%s($m)'%pred)):raise RuntimeError('restored scalar guard')
        print('METADATA',i,c['code'],decl,c['scalar_flag'])
    guard=c['guard']""")
    return s


def vector(c,word,k):
    op,ac,x=c['op'],c['ac'],c['x'];y=word&HALF;imm=op>=0o600 and not op&8
    a,b=VALUES[k%len(VALUES)],VALUES[(k+3)%len(VALUES)];index=0;ea=y
    if x:
        if imm:index=VALUES[(k+1)%len(VALUES)];ea=(y+index)&HALF
        else:
            ea=(3,ac,x,0o1200,0o37777)[k%5];index=((ea-y)&HALF)|(VALUES[(k+1)%len(VALUES)]&~HALF)
    if x and x==ac:a=index
    if imm:b=ea
    elif ea==ac:b=a
    elif x and ea==x:b=index
    if op>=0o600:
        mask=(((b&HALF)<<18)|(b>>18))&WORD
        if imm:
            rhs=((index<<18)+(c['y']<<18))&WORD
            require(mask==rhs,'RTL index-mask identity')
        else:require(mask==((b<<18)|(b>>18))&WORD,'RTL rotated mask')
    return (op,ac,x,0,y,ea,0,a,b,index)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='15c82b58ab6b8998e494f20169c837dcf80682837f41fa21892de1ee929844cb','parent');root=ROOT.parent
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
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
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==8,'template domain');md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V240.json');defs={r['id']:r for r in md['definitions']};groups=[]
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
        log=(d/'gdb.log').read_text();require(len(re.findall(r'^METADATA ',log,re.M))==sum(c['decl'] is not None for c in cs),'metadata count');require('exited normally' in log and 'PRINT_DONE %d\n'%len(cs) in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer completeness '+name);s=d/'assembled.s';s.write_text('.text\n'+(d/'printer.s').read_text());o=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',o,s],check=True,timeout=60);obj=O['object_data'](O['words'](o));text=obj['text'];require(not obj['data'] and not obj['bss'],'unexpected sections');rel={r[3]:r for r in obj['relocs']};require(len(rel)==len(obj['relocs']),'duplicate relocation');used=set();words=[]
        for i,c in enumerate(cs):
            require(text[i]==c['word'],'encoded word %s %d %s: %012o != %012o'%(name,i,c['id'],text[i],c['word']))
            if c['literal'] is not None:
                sec,typ,target,off,sym,add=rel.pop(i);require((sec,typ,target,sym)==(1,1,1,0) and len(cs)<=add<len(text) and text[add]==c['literal'],'literal relocation/value');used.add(add);words.append(text[i]|(0o2000+add))
            else:require(i not in rel,'unexpected relocation');words.append(text[i])
        require(not rel and used==set(range(len(cs),len(text))) and 0o2000+len(text)<0o40000,'pool extent');print('PASS printer',name,len(cs),flush=True);return dict(profile=name,cases=len(cs),literal_words=len(used),literal_relocations=len(obj['relocs']),printer_sha256=sha(d/'printer.s'),object_sha256=sha(o),seed_sha256=sha(d/'seed.s'),gdb_script_sha256=sha(d/'printer.gdb'),resolved=words)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:profiles=list(ex.map(printerjob,groups))
    joins=defaultdict(list);vectors=[];expected={};model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    for (name,_,_,cs),r in zip(groups,profiles):
        for c,word in zip(cs,r.pop('resolved')):
            first=len(vectors)
            for k in range(16):
                v=vector(c,word,k);op,ac,x,ind,y,ea,ptr,av,bv,index=v;t=model['word_ticks'](op,ac,av,bv,[(y,index if x else None,False)]);expected[len(vectors)]=(op,0,t);vectors.append(v)
            joins[c['id']].append(dict(profile=name,kind=c['kind'],word='%012o'%word,first=first,last=len(vectors)-1,decl=c['decl'],scalar_flag=c['scalar_flag']))
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=dict(load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')['source_sha256']);src=ROOT/'misc/compat/test-aap-price-static-word-v231.c';vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log'
    with vec.open('x') as out:
        for k,v in enumerate(vectors):out.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for f in (data,w/'repeat.tsv'):
        with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=180)
    require(sha(data)==sha(w/'repeat.tsv'),'sample repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'));compare=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))['compare'];compare(rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:compare(bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    reports=dict(word=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),negative_controls=3,repeat_identical=True));print('PASS word',len(rows),'exact intervals',flush=True)
    sources[str(Path(__file__).relative_to(root))]=sha(Path(__file__));end=bind()
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source drift '+n)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    require(set(joins)=={p['id'] for p in paths},'path domain');result=dict(schema='gcc-pdp6-scalar-mask-v243',parent_sha256=sha(PARENT),cc1_sha256=ccsha,source_sha256=sources,measurement_source_drift=drift,retained_source_drift=end,profiles=profiles,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status'],cases=joins[p['id']]) for p in paths],reports=reports,printer_cases=sum(r['cases'] for r in profiles),samples=sum(r['samples'] for r in reports.values()),scope='Selected actual scalar metadata and mask printer operands; QI low-nine payload and whole physical store, not general SI sign-extension equivalence; indexed mask RTL identity, direct/indexed word contexts, not full recognition/reachability or arbitrary metadata.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 8 scalar/mask templates;',result['printer_cases'],'printer words;',result['samples'],'intervals',flush=True)

if __name__=='__main__':main()
