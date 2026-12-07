#!/usr/bin/env python3
"""Selected PDP-6 control-flow and stack templates.

Use the current generated template table, independently encode each word,
validate operand predicates and selected constraints, resolve literal pools,
then measure control transfer and stack contexts.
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
PARENT=M/'PDP6-GCC-FP-CONTEXT-FINAL-20261206-V244.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
sha,load,require=V['sha'],V['load'],V['require']
WORD,HALF,VALUES=V['WORD'],V['HALF'],V['VALUES']
CODES=(374,376,386,387,408,414,560,562)


C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py'))
MODEL=runpy.run_path(str(C['MODEL']))
EA=runpy.run_path(str(S['EA']))


def cases_for(p):
    op=int(p['sequence'][0]['encodings'][0]['opcode'],8);code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]) if '/alt' in p['id'] else 0;ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'}
    cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()}
    def reg(a):return ('reg','SI',a)
    def con(a):return ('const','VOID',a)
    def mem(x,y):return ('mem','SI',x,y)
    def make(d,ac,x,y,kind,ind=0,lit=None,label=False):
        require(set(d)==set(ops),'operand domain '+p['id'])
        return dict(id=p['id'],code=code,alt=alt,op=op,ac=ac,x=x,y=y&HALF,ind=ind,literal=lit,label=label,kind=kind,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints={n:cons.get(n,'') for n in ops},modes={n:o['mode'] or 'VOID' for n,o in ops.items()},guard='',word=(op<<27)|(ac<<23)|(ind<<22)|(x<<18)|(y&HALF))
    if code==374:yield make({},0,0,0,'nop')
    elif code==376:
        if alt==0:
            for x in range(1,16):yield make({0:reg(x)},0,x,0,'register-jump')
        elif alt==1:
            for y in (0o1100,0o1400,0o37777):yield make({0:con(y)},0,0,y,'numeric-jump')
            yield make({0:('labelref','SI')},0,0,0,'label-jump',label=True)
        elif alt==2:
            for y in (0o1100,0o1400,0o37777):
                for h in (0,0o100000,0o400000):
                    v=(h<<18)|y;yield make({0:con(v-(1<<36) if v&(1<<35) else v)},0,0,0,'literal-jump',ind=1,lit=v)
        else:
            for e in range(1,16):yield make({0:reg(e)},0,0,e,'register-pointer',ind=1)
            for e in (3,0o1200,0o37777):yield make({0:mem(0,e)},0,0,e,'memory-pointer',ind=1)
            for x in (1,7,14,15):
                for y in (-1,0,1):yield make({0:mem(x,y)},0,x,y,'indexed-pointer',ind=1)
    elif code==386:
        for y in (0o1100,0o1400,0o37777):yield make({0:mem(0,y),1:con(0),2:reg(15)},15,0,y,'direct-call')
        for x in (1,7,14):
            for y in (-1,0,1):yield make({0:mem(x,y),1:con(0),2:reg(15)},15,x,y,'indexed-call')
    elif code==387:
        for x in range(1,16):yield make({0:reg(x),1:('label','VOID'),2:('label','VOID')},0,x,0,'table-jump',ind=1,label=True)
    elif code==408:yield make({0:('pop','SI',15)},15,0,0,'return')
    elif code==414:
        for e in range(15):yield make({0:reg(15),1:reg(e),2:reg(15)},15,0,e,'register-push')
        for e in (3,0o1200,0o37777):yield make({0:reg(15),1:mem(0,e),2:reg(15)},15,0,e,'memory-push')
        for x in (1,7,14):
            for y in (-1,0,1):yield make({0:reg(15),1:mem(x,y),2:reg(15)},15,x,y,'indexed-push')
    else:
        require(code in (560,562),'peephole')
        for ac in (1,4,11,14):yield make({0:reg(ac),1:('label','VOID')},ac,0,0,'label-peephole',label=True)


def gdb_script(cases,bits,arch):
    s=V['gdb_script'](cases,bits,arch)
    needle="    elif typ=='zero':v=val('const_tiny_rtx[0][%smode]'%mode)"
    require(needle in s,'constructor hook')
    s=s.replace(needle,needle+"""
    elif typ=='label':v=val('$lab')
    elif typ=='labelref':v=val('gen_rtx_fmt_e(LABEL_REF,SImode,$lab)')
    elif typ=='pop':
        gdb.execute('set $r=gen_rtx_REG(SImode,%d)'%args[0])
        gdb.execute('set $a=gen_rtx_fmt_e(POST_DEC,SImode,$r)')
        v=val('gen_rtx_MEM(SImode,$a)')""")
    s=s.replace('for i,c in enumerate(cases):','gdb.execute("set $lab=gen_label_rtx()")\nprint("LABEL",int(val("$lab->fld[5].rtint")))\nif bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nif int(val("target_flags")) & 0x1000:raise RuntimeError("extended profile")\nfor i,c in enumerate(cases):')
    s=s.replace("        letter=c['constraints'][n]", """        letter=c['constraints'][n]
        if letter=='IS':
            if not (d[0]=='const' and int(val('(int)pdp10_const_ok_for_letter_p(%d,73)'%d[2])) or d[0]=='labelref' and int(val('(int)pdp10_extra_constraint($operand,83)'))):raise RuntimeError('IS constraint')
        if letter=='x' and (d[0]!='reg' or d[2]==0):raise RuntimeError('index constraint')
        if letter=='r' and d[0]!='reg':raise RuntimeError('register constraint')
        if letter=='m' and d[0]!='mem':raise RuntimeError('memory constraint')
        if letter=='rm' and d[0] not in ('reg','mem'):raise RuntimeError('rm constraint')
        if letter.isdecimal() and int(val('(int)rtx_equal_p($operand,$ops[%d])'%int(letter)))!=1:raise RuntimeError('matching operand')
        if letter=='i' and d[0]!='const':raise RuntimeError('immediate constraint')""")
    return s


def vectors_for(c,word,k):
    op,ac,x,ind=c['op'],c['ac'],c['x'],c['ind'];y=word&HALF
    index=0;ea=y;ptr=0
    if op in (0o260,0o261,0o263):
        if x:
            ea=(3,0o1200,0o37777)[k%3] if op==0o261 else (0o1100,0o1400,0o37777)[k%3]
            index=((ea-y)&HALF)|(VALUES[k%len(VALUES)]&~HALF)
        top=(0o2000,0o3000,0o37600,0o2001)[k%4]
        if top==ea:top+=2
        sp=((0o777700,0o777777,0,0o400000)[k%4]<<18)|(top-1)
        pc=ea if op==0o260 else 0o1100 if op==0o263 else 0o1001
        data=0o765432001100 if op==0o263 else VALUES[(k+3)%len(VALUES)]
        if x and x==ea:data=index
        return 'stack',(op,x,y,ea,pc,sp,index,data,k%16)
    a=VALUES[k%len(VALUES)];b=0
    if op==0o254 and ind:
        ptr=y
        if x:
            ptr=y if c['kind']=='table-jump' and k%4==0 else (3,0o1200,0o37777)[k%3]
            if ptr==x:ptr=0o1400
            index=((ptr-y)&HALF)|(VALUES[k%len(VALUES)]&~HALF)
        ea=(0o1100,0o1400,0o37777)[k%3] if c['literal'] is None else c['literal']&HALF
        if ptr==ea:ea=0o1600
        if c['kind']=='table-jump' and ptr==y:ea=0o1100
        # Use the actual literal word, not a reconstructed RH alone.
        if c['literal'] is not None:
            require(ea==c['literal']&HALF,'literal target alias');b=c['literal']
        else:b=ea
    elif x:
        ea=(0o1100,0o1400,0o37777)[k%3];index=((ea-y)&HALF)|(VALUES[k%len(VALUES)]&~HALF)
    return 'control',(op,ac,x,ind,y,ea,ptr,a,b,index,k%16)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='a432e370bc13a66452382569008aeb4add24a5f46327cf6d8021465302758d33','parent');root=ROOT.parent
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    ancestry={}
    for tag,h in (('CONTROL-PRICE-FINAL-20261206-V210','9168ad670e1b438ad72746838e1437bf089c193164c83a310774fee408baf03f'),('STACK-PRICE-FINAL-20261206-V215','f86291e8e40cf8bcb0ed1b6e937e3f725c6d04964eae01307e66fdd0fdb8f031')):
        f=M/('PDP6-GCC-'+tag+'.json');require(sha(f)==h,'historical proof');ancestry[f.name]=h
        for n,h in load(f)['manifests'].items():require(sha(M/n)==h,'historical evidence '+n);ancestry[n]=h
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
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==11,'template domain');md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V240.json');defs={r['id']:r for r in md['definitions']};groups=[]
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
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(cs) in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer completeness '+name);s=d/'assembled.s';label=int(re.search(r'^LABEL (\d+)$',log,re.M)[1]);s.write_text('.text\n'+(d/'printer.s').read_text()+'%%L%d:\n .word 01100\n'%label);o=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',o,s],check=True,timeout=60);obj=O['object_data'](O['words'](o));text=obj['text'];require(not obj['data'] and not obj['bss'],'unexpected sections');rel={r[3]:r for r in obj['relocs']};require(len(rel)==len(obj['relocs']),'duplicate relocation');used={len(cs)};words=[]
        require(text[len(cs)]==0o1100,'label word')
        for i,c in enumerate(cs):
            require(text[i]==c['word'],'encoded word %s %d %s: %012o != %012o'%(name,i,c['id'],text[i],c['word']))
            if c['literal'] is not None or c['label']:
                sec,typ,target,off,sym,add=rel.pop(i);require((sec,typ,target,sym)==(1,1,1,0) and len(cs)<=add<len(text),'relocation');require(add==len(cs) if c['label'] else text[add]==c['literal'],'relocation addend');used.add(add);words.append(text[i]|(0o2000+add))
            else:require(i not in rel,'unexpected relocation');words.append(text[i])
        require(not rel and used==set(range(len(cs),len(text))) and 0o2000+len(text)<0o40000,'pool extent');print('PASS printer',name,len(cs),flush=True);return dict(profile=name,cases=len(cs),literal_words=len(used)-1,literal_relocations=sum(c['literal'] is not None for c in cs),label_relocations=sum(c['label'] for c in cs),printer_sha256=sha(d/'printer.s'),object_sha256=sha(o),seed_sha256=sha(d/'seed.s'),gdb_script_sha256=sha(d/'printer.gdb'),resolved=words)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:profiles=list(ex.map(printerjob,groups))
    joins=defaultdict(list);vectors=defaultdict(list);expected=defaultdict(dict)
    for (name,_,_,cs),r in zip(groups,profiles):
        for c,word in zip(cs,r.pop('resolved')):
            first=None
            for k in range(16):
                family,v=vectors_for(c,word,k);key=len(vectors[family]);first=key if first is None else first;vectors[family].append(v)
                if family=='stack':taken,t=S['predict']((key,)+v,EA)
                else:
                    op,ac,x,ind,y,ea,ptr,av,bv,index,flags=v;steps=[(y,index if x else None,bool(ind))]+([(ea,None,False)] if ind else []);taken,t=C['prediction'](MODEL,op,ac,av,bv,steps,flags)
                expected[family][key]=(v[0],int(taken),t)
            joins[c['id']].append(dict(profile=name,kind=c['kind'],sample_family=family,word='%012o'%word,first=first,last=len(vectors[family])-1))
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources={**load(M/'PDP6-GCC-CONTROL-PRICE-20261206-V210.json')['source_sha256'],**load(M/'PDP6-GCC-STACK-PRICE-20261206-V215.json')['source_sha256']};reports={}
    for family,srcname,fmt,check in (('control','test-aap-price-control-v245.c','%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d\n',C['check']),('stack','test-aap-price-stack-v245.c','%d %03o %d %06o %06o %06o %012o %012o %012o %d\n',S['check'])):
        src=ROOT/'misc/compat'/srcname;sources[str(src.relative_to(root))]=sha(src);d=w/family;d.mkdir();vec=d/'vectors.tsv';data=d/'samples.tsv';exe=d/'probe';log=d/'probe.log'
        with vec.open('x') as out:
            for k,v in enumerate(vectors[family]):out.write(fmt%((k,)+v))
        subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
        for f in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=180)
        require(sha(data)==sha(d/'repeat.tsv'),'sample repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'));check(rows,expected[family])
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad,expected[family])
            except ValueError:pass
            else:raise ValueError('negative accepted')
        reports[family]=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),negative_controls=3,repeat_identical=True);print('PASS',family,len(rows),'exact intervals',flush=True)
    sources[str(Path(__file__).relative_to(root))]=sha(Path(__file__));end=bind()
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'prior evidence source drift '+n)
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    require(set(joins)=={p['id'] for p in paths},'path domain');result=dict(schema='gcc-pdp6-control-stack-v245',parent_sha256=sha(PARENT),cc1_sha256=ccsha,historical_manifest_sha256=ancestry,source_sha256=sources,measurement_source_drift=drift,retained_source_drift=end,profiles=profiles,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status'],cases=joins[p['id']]) for p in paths],reports=reports,printer_cases=sum(r['cases'] for r in profiles),samples=sum(r['samples'] for r in reports.values()),scope='Selected control and conventional AC17 stack contexts; actual emitted instructions and local label/literal relocations, no arbitrary stack register, nested indirection, or full RTL recognition claim.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 11 control/stack templates;',result['printer_cases'],'printer words;',result['samples'],'intervals',flush=True)

if __name__=='__main__':main()
