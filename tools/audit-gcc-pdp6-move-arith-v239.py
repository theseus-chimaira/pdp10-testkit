#!/usr/bin/env python3
"""Actual GCC Boolean/halfword static template and bounded machine contexts.

Use the current generated table and operand printer. Synthetic operands
are not claims of RTL recognition or C-language reachability. Verify
literal pools/relocations separately from instruction fields and test the
resolved machine words with the independent v231 word and timing models.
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

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
PARENT = M/'PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json'
V = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-count-context-v235.py'))
sha, load, require = V['sha'], V['load'], V['require']
WORD, HALF, VALUES = V['WORD'], V['HALF'], V['VALUES']
SOURCE = ROOT/'misc/compat/test-aap-price-static-word-v231.c'
LITERALS = (0, 1, -1, 0o400000, 0o123456701234, -0o123456701234)


def choices(path, op, ac):
    """Independent operand shape choices; match constraints, not just text."""
    ops = {o['number']:o for o in path['constraints'] if 'selected_constraint' in o}
    t = path['template'].split('%;',1)[0].split(None,1)[1]
    # The first syntactic operand is the instruction AC, except single
    # operand memory forms, for which the implied AC is zero.
    if ',' in t:
        left,right=t.split(',',1)
        n=int(left[1:]);require(left=='%%%d'%n and ops[n]['letters']=='r' or left=='%%%d'%n and ops[n]['letters'] in ('rm','x'),'AC field '+path['id'])
        base={n:('reg',ops[n]['mode'],ac)}
    else:
        right=t;ac=0;base={}
    def bind(n,v):
        return dict(base,**{})|{n:v}
    # Each tuple is a concrete operand mapping and independently known
    # opcode AC/X/Y; literal contents are kept separately until relocation.
    m=re.fullmatch(r'%([CW a]?)(\d+)',right)
    idx=re.fullmatch(r'(?:%(\d+))?\(%(\d+)\)',right)
    lit=re.fullmatch(r'\[%(\d+)\]',right)
    if not right:
        yield base,ac,0,0,None,'implicit-E'
    elif re.fullmatch('[0-7]+',right):
        yield base,ac,0,int(right,8),None,'fixed'
    elif idx:
        kn,xn=idx.groups();xn=int(xn)
        for x in sorted({1,7,14,ac or 1}):
            for k in ((0,1,HALF,0o400000) if kn is not None else (0,)):
                d=bind(xn,('reg',ops[xn]['mode'],x))
                if kn is not None:d[int(kn)]=('const','VOID',k)
                yield d,ac,x,k,None,'indexed-immediate'
    elif lit:
        n=int(lit[1]);require(ops[n]['letters']=='i','literal constraint')
        for k in LITERALS:yield bind(n,('const','VOID',k)),ac,0,0,k&WORD,'literal'
    elif m:
        fmt,n=m.groups();n=int(n);o=ops[n];c=o['letters'];mode=o['mode']
        if fmt=='C':
            require(c=='P','complement constraint')
            for k in (0,1,0o777,0o400000,HALF):yield bind(n,('const','VOID',~k)),ac,0,k,None,'complement-immediate'
        elif fmt=='a':
            require(c=='p','address constraint')
            for y in (0,1,0o1200,HALF):yield bind(n,('const','VOID',y)),ac,0,y,None,'address-immediate'
            for x in sorted({1,7,14,ac or 1}):
                for y in (-1,0,1,HALF):yield bind(n,('addr','SI',x,y)),ac,x,y&HALF,None,'address-indexed'
        elif c=='I':
            for k in (0,1,0o777,0o400000,HALF):yield bind(n,('const','VOID',k)),ac,0,k,None,'immediate'
        else:
            require(c in ('r','x','m','rm'),'operand class '+path['id'])
            if 'r' in c or c=='x':
                for e in sorted({1,7,14,ac or 1}):yield bind(n,('reg',mode,e)),ac,0,e,None,'register'
            if 'm' in c:
                for e in (3,0o1200,0o37777):yield bind(n,('mem',mode,0,e)),ac,0,e,None,'memory-direct'
                # HI indexed MEM addresses are only legal for frame
                # registers; W prints the containing physical word.
                for x in ((14,15) if mode in ('HI','QI') else sorted({1,7,14,ac or 1})):
                    for y in (-1,0,1):yield bind(n,('mem',mode,x,y)),ac,x,y&HALF,None,'memory-indexed'
    else:raise ValueError('unknown template '+path['id']+' '+right)


def cases_for(path):
    op=int(path['opcodes'][0],8);ops={o['number']:o for o in path['constraints'] if 'selected_constraint' in o}
    t=path['template'].split('%;',1)[0];single=',' not in t
    for a in ((0,) if single else (1,7,14)):
        for d,ac,x,y,lit,kind in choices(path,op,a):
            for n,o in ops.items():
                c=o['letters']
                if c.isdecimal():
                    src=d[int(c)];d[n]=(src[0],o['mode'],*src[2:])
                elif c=='R':d[n]=('zero',o['mode'])
            require(set(d)==set(ops),'unbound operand '+path['id'])
            for n,o in ops.items():
                typ,mode,*args=d[n];c=o['letters']
                require(c.isdecimal() or c in ('r','x','rm','m','I','P','i','p','R'),'constraint '+c)
                require(typ=='reg' if c in ('r','x') else typ=='mem' if c=='m' else typ in ('reg','mem') if c=='rm' else True,'operand class')
                if c=='x':require(args[0]!=0,'AC0 index')
            yield dict(id=path['id'],code=path['code'],alt=int(path['id'].rsplit('/alt',1)[1]),op=op,ac=ac,x=x,y=y,literal=lit,kind=kind,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints={n:o['letters'] for n,o in ops.items()},modes={n:o['mode'] or 'VOID' for n,o in ops.items()},guard=path['guard'],word=(op<<27)|(ac<<23)|(x<<18)|y)


def gdb_script(cases,bits,arch):
    # Reuse the already validated stream isolation and generated-table
    # call, extending only the operand creation and predicate checks.
    s=V['gdb_script'](cases,bits,arch)
    s=s.replace("    else:\n        x,y=args", "    elif typ=='zero':v=val('const_tiny_rtx[0][%smode]'%mode)\n    else:\n        x,y=args")
    s=s.replace("gdb.set_convenience_variable('addr',a);v=val('gen_rtx_MEM(SImode,$addr)')", "gdb.set_convenience_variable('addr',a)\n        if typ=='addr':v=a\n        else:\n            v=val('gen_rtx_MEM(%smode,$addr)'%mode)\n            gdb.set_convenience_variable('mem',v);gdb.execute('set $mem->frame_related=1');gdb.execute('call set_mem_align($mem,36)',to_string=True)")
    s=s.replace("mode=d[1] if d[0]!='const' else 'SI'", "mode=c['modes'][n]")
    old="        if d[0]=='const' and not int(val('(int)pdp10_const_ok_for_letter_p(%d,75)'%d[2])):raise RuntimeError('K constraint '+c['id'])"
    require(old in s,'constraint injection source')
    s=s.replace(old,"""        letter=c['constraints'][n]
        if letter in ('I','P') and not int(val('(int)pdp10_const_ok_for_letter_p(%d,%d)'%(d[2],ord(letter)))):raise RuntimeError('integer constraint '+c['id'])
        if letter=='R' and not int(val('(int)pdp10_extra_constraint($operand,82)')):raise RuntimeError('zero constraint '+c['id'])
    guard=c['guard']
    if guard.startswith('pdp10_scalar_mem_p'):
        n=int(guard.split('operands[')[1][0])
        if not int(val('(int)pdp10_scalar_mem_p($ops[%d])'%n)):raise RuntimeError('scalar guard '+c['id'])
    elif guard.startswith('MEM_ALIGN'):
        if int(val('$ops[0]->fld[1].rtmem->align'))!=36:raise RuntimeError('alignment guard')
    elif guard and 'pdp10_const_ok_for_letter_p' not in guard:raise RuntimeError('unknown guard '+guard)""")
    return s


def vector(c,word,k):
    op,ac,x,y=(c[n] for n in ('op','ac','x','y'));y=word&HALF;imm=op&3==1
    a,b=VALUES[k%len(VALUES)],VALUES[(k+3)%len(VALUES)]
    ea=y;index=0
    if x:
        if imm:index=VALUES[(k+1)%len(VALUES)];ea=(y+index)&HALF
        else:
            ea=(3,ac,x,0o1200,0o37777)[k%5];index=((ea-y)&HALF)|(VALUES[(k+1)%len(VALUES)]&~HALF)
    if x and x==ac:a=index
    if imm:b=ea
    elif c['literal'] is not None:b=c['literal']
    elif ea==ac:b=a
    elif x and ea==x:b=index
    return (op,ac,x,0,y,ea,0,a,b,index)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4);a=ap.parse_args();w=a.work;root=ROOT.parent
    prior=load(PARENT);require(sha(PARENT)=='92fac019369760519daee91c40ec48555597f35bedb057a92ee47f2bb2077869','v235 anchor')
    ancestors={PARENT.name:sha(PARENT)}
    for f in (PARENT.name,'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json','PDP6-GCC-STATIC-LENGTH-FINAL-20261206-V233.json','PDP6-GCC-STATIC-WORD-FINAL-20261206-V231.json'):
        q=load(M/f);ancestors[f]=sha(M/f)
        for n,h in q['manifests'].items():require(sha(M/n)==h,'evidence '+n);ancestors[n]=h
    require(sha(M/'PDP6-GCC-REBIND-FINAL-20261206-V237.json')==prior['parent_sha256'],'v237 lineage')
    seq=load(M/'PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json');md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V236.json')
    v231=load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')
    for n,h in v231['source_sha256'].items():require(sha(root/n)==h,'word oracle source '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';ccsha=sha(cc1);require(ccsha==prior['driver_selection']['cc1']==md['cc1_sha256']==sha(a.build_gcc/'cc1'),'compiler')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(root/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        require(not (a.prefix/'bin/kcc').exists(),'KCC isolation')
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        require(sha(cc1)==ccsha,'compiler drift');return drift
    drift=bind();cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();gdb=Path(shutil.which('gdb')).resolve();sources=dict(v231['source_sha256']);sources.update({str(n.relative_to(root)):sha(n) for n in (Path(__file__),ROOT/'tools/audit-gcc-pdp6-count-context-v235.py',root/'pdp10-gcc/gcc/final.c',root/'pdp10-gcc/gcc/config/pdp10/pdp10.c',root/'pdp10-gcc/gcc/config/pdp10/pdp10.h')})
    paths=[p for p in seq['paths'] if p['words']==1 and len(p['opcodes'])==1 and (0o200<=int(p['opcodes'][0],8)<=0o217 or 0o270<=int(p['opcodes'][0],8)<=0o277) and p['id'] not in ('define_insn:bf9ba79638f91c7c/alt0','define_insn:f209581fbc6f9248/alt0','define_insn:c1b684eb53e71f66/alt0','define_insn:move_two_halves/alt0','define_insn:*MOVS/alt0','define_insn:*MOVS/alt1','define_insn:movsf/alt2','define_insn:movsf/alt3')];require(len(paths)==45,'template domain')
    defs={x['id']:x for x in md['definitions']}
    current={x['id']:x for x in load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V237.json')['static_paths']}
    for p in paths:
        d=defs[p['id'].rsplit('/',1)[0]];q=current[p['id']];require(d['generated'][0]['code']==p['code'] and q['definition_sha256']==d['sha256'] and q['template']==p['template'],'current definition')
        p['status']=q['status'];ops={o['number']:o for o in d['operands'] if 'predicate' in o}
        for c in p['constraints']:
            if 'selected_constraint' not in c:continue
            o=ops[c['number']];selected=q['constraints'][str(c['number'])];c.update(predicate=o['predicate'],constraints=o['constraints'],selected_constraint=selected,letters=selected.lstrip('=+&%'))
    require(sum(p['status']=='unobserved-template-context-review' for p in paths)==34,'new witness domain')
    w.mkdir();seed='unsigned f(unsigned x) { return x << 3; }\n';O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'));groups=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);profile='%s-%d-tunedefault-nonsize'%('base' if arch=='base' else '166',bits)
            cases=[c for p in paths if p['profiles'][profile]!='excluded' for c in cases_for(p)]
            groups.append((name,bits,arch,cases))
    def printerjob(group):
        name,bits,arch,cases=group;d=w/name;d.mkdir();(d/'seed.c').write_text(seed,encoding='ascii');(d/'printer.gdb').write_text(gdb_script(cases,bits,arch),encoding='ascii')
        subprocess.run([cc1,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
        with (d/'gdb.log').open('wb') as f:subprocess.run([gdb,'-nx','-batch','-x','printer.gdb',cc1],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=900)
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(cases) in log and len(re.findall(r'^PRINT ',log,re.M))==len(cases),'printer completeness '+name);require((d/'seed.s').read_bytes()==(d/'plain.s').read_bytes(),'observer changed seed '+name)
        (d/'assembled.s').write_text('.text\n.globl probe\nprobe:\n'+(d/'printer.s').read_text(),encoding='ascii');out=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',out,d/'assembled.s'],check=True,timeout=60)
        obj=O['object_data'](O['words'](out));text=obj['text'];require(not obj['data'] and not obj['bss'],'unexpected sections');rel={r[3]:r for r in obj['relocs']};require(len(rel)==len(obj['relocs']),'duplicate relocation');used=set();words=[]
        for i,c in enumerate(cases):
            require(text[i]==c['word'],'encoded word %s %d %s got %012o want %012o'%(name,i,c['id'],text[i],c['word']))
            if c['literal'] is not None:
                sec,typ,target,off,sym,add=rel.pop(i);require((sec,typ,target,sym)==(1,1,1,0) and len(cases)<=add<len(text) and text[add]==c['literal'],'literal relocation/value');used.add(add);words.append(text[i]|(0o2000+add))
            else:require(i not in rel,'unexpected relocation');words.append(text[i])
        require(not rel and used==set(range(len(cases),len(text))) and 0o2000+len(text)<0o40000,'literal pool domain')
        print('PASS compiler templates',name,len(cases),'literal words',len(used),flush=True)
        return dict(profile=name,cases=len(cases),literal_words=len(used),printer_sha256=sha(d/'printer.s'),object_sha256=sha(out),seed_sha256=sha(d/'seed.s'),gdb_script_sha256=sha(d/'printer.gdb'),resolved_words=words)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:printed=list(ex.map(printerjob,groups))
    vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log';model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));expected={};joins=defaultdict(list);vectors=[]
    for (name,_,_,cases),r in zip(groups,printed):
        for c,word in zip(cases,r.pop('resolved_words')):
            k=len(vectors);rows=[vector(c,word,j) for j in range(len(VALUES))];joins[c['id']].append(dict(profile=name,first=k,last=k+len(rows)-1,word='%012o'%word,kind=c['kind']));vectors.extend(rows)
    require(set(joins)=={p['id'] for p in paths},'printer path coverage')
    with vec.open('x',encoding='ascii') as f:
        for k,v in enumerate(vectors):
            op,ac,x,ind,y,ea,ptr,av,bv,index=v;steps=[(y,index if x else None,False)];expected[k]=(op,0,model['word_ticks'](op,ac,av,bv,steps));f.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vec.open('rb') as i,data.open('xb') as o,log.open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=600)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'));C['compare'](rows,expected)
    controls={'missing':rows[:-1],'duplicate':rows+[rows[0]],'wrong-tick':[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:],'wrong-opcode':[dict(rows[0],opcode_octal='145')]+rows[1:]}
    for n,bad in controls.items():
        try:C['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('accepted negative '+n)
    end=bind();require(set(end)|set(drift)<=set(prior['retained_source_drift']),'unreviewed drift path')
    for n,h in sources.items():require(sha(root/n)==h,'source drift '+n)
    result=dict(schema='gcc-pdp6-move-arith-v239',parent_sha256=sha(PARENT),manifest_sha256=ancestors,cc1_sha256=ccsha,source_sha256=sources,measurement_source_drift=drift,retained_source_drift=end,host_cc_sha256=sha(cc),gdb_sha256=sha(gdb),profiles=printed,paths=[dict(id=p['id'],code=p['code'],status='bounded-printer-machine-context',previous_status=p['status'],guard=p['guard'],template=p['template'],cases=joins[p['id']]) for p in paths],printer_cases=sum(r['cases'] for r in printed),samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),negative_controls=list(controls),scope='Selected ordinary MOVE/ADD/SUB templates; excludes special metadata, rotate operators and floating/paired literals. Actual template table and printer, selected hard RTL operands; bounded direct/indexed AC/core and literal contexts, result and PC and timing; not flags, source reachability, arbitrary memory metadata or full RTL semantics.',kcc_used=False,kcc_requalified=False,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(paths),'template alternatives;',result['printer_cases'],'printer cases;',len(rows),'machine intervals',flush=True)


if __name__=='__main__':main()
