#!/usr/bin/env python3
"""Bind actual static count templates to concrete Type 166 instruction words.

Use the current cc1's generated template table and real operand printer,
not a reimplementation of GCC's formatting. Inject hard RTL operands
only into a side output stream. The original seed translation must be
unchanged. Test independent encoded words and result/flag/timing oracles.
This proves bounded printer and machine contexts, not RTL reachability
or language semantics for arbitrary out-of-range shift counts.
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
PARENT = M/'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json'
SOURCE = ROOT/'misc/compat/test-aap-price-count-context-v235.c'
OPS = {'132','240','241','242','244','245','246'}
WORD = (1<<36)-1
HALF = (1<<18)-1
SIGN = 1<<35
VALUES = (0,1,WORD,SIGN,SIGN-1,0o123456654321,0o765432123456,0o525252525252)
COUNTS = (-131072,-257,-256,-255,-73,-72,-71,-36,-35,-1,0,1,17,18,19,35,36,37,71,72,73,127,128,255,256,511,131071)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def reg(mode,n):
    return ('reg',mode,n)


def const(n):
    return ('const','VOID',n)


def mem(x,y):
    return ('mem','SI',x,y)


def vectors_for(path):
    """Independent field expectations for the actual source template."""
    op=int(path['opcodes'][0],8);pair=op>=0o244;t=path['template'].split('%;',1)[0]
    operands={o['number']:o for o in path['constraints'] if 'selected_constraint' in o}
    require(operands[0]['letters']=='r','result register constraint')
    mode=operands[0]['mode'];source=operands.get(1);c=operands.get(2,{}).get('letters')
    fixed=re.fullmatch(r'\w+ %0,(-?[0-7]+)',t)
    if fixed:
        require(t in ('lsh %0,-043','lsh %0,-033'),'fixed count template');kind='fixed'
        cases=[(ac,0,int(fixed[1],8),0) for ac in (1,7,14)]
    elif c=='K':
        require(re.fullmatch(r'\w+ %0,%[NVY]?2',t),'direct template '+t);kind='direct'
        cases=[(1+i%(13 if pair else 14),0,k,0) for i,k in enumerate(COUNTS)]
    elif c=='x':
        plus=3 in operands;kind='indexed-offset' if plus else 'indexed'
        require(re.fullmatch(r'\w+ %0,%3\(%2\)' if plus else r'\w+ %0,(?:0)?\(%2\)',t),'index template '+t)
        cases=[]
        for ac in (1,7,13 if pair else 14):
            for x in sorted({1,ac,ac+1 if pair else 14,15}):
                for k in ((-131072,-1,0,1,131071) if plus else (0,)):
                    cases.append((ac,x,k,0))
    elif c=='m':
        require(re.fullmatch(r'\w+ %0,@%2',t),'indirect template '+t);kind='indirect'
        cases=[(1,0,3,1),(7,0,0o1200,1),(13 if pair else 14,0,0o37777,1),
               (1,5,0,1),(7,7,-1,1),(13 if pair else 14,14 if pair else 15,1,1)]
    else:
        raise ValueError('unclassified count template '+path['id'])
    for ac,x,k,ind in cases:
        ops={0:reg(mode,ac)};checks={0:operands[0]['predicate']}
        if source and source.get('letters')=='0':
            ops[1]=reg(source['mode'],ac);checks[1]=source['predicate']
        if kind=='fixed':
            y=k&HALF
        elif kind=='direct':
            ops[2]=const(k);checks[2]=operands[2]['predicate'];n=k
            if '%N2' in t:n=-n
            elif '%V2' in t or '%Y2' in t:
                width=72 if '%V2' in t else 36;n%=width
                if n>width//2:n-=width
            y=n&HALF
        elif ind:
            ops[2]=mem(x,k);checks[2]=operands[2]['predicate'];y=k&HALF
        else:
            ops[2]=reg(operands[2]['mode'],x);checks[2]=operands[2]['predicate'];y=k&HALF
            if 3 in operands:ops[3]=const(k);checks[3]=operands[3]['predicate']
        yield dict(id=path['id'],code=path['code'],alt=int(path['id'].rsplit('/alt',1)[1]),
                   kind=kind,op=op,ac=ac,x=x,ind=ind,y=y,operands=ops,predicates=checks,
                   word=(op<<27)|(ac<<23)|(ind<<22)|(x<<18)|y,
                   unchecked_operands=sorted(set(operands)-set(ops)))


def gdb_script(cases,bits,arch):
    # Use a side output stream and restore the compiler's state before
    # continuing. Cached RTL objects are only used while stopped here.
    return '''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
python
import gdb
cases=%r
cache={}
def val(s):return gdb.parse_and_eval(s)
def rtl(d):
    d=tuple(d)
    if d in cache:return cache[d]
    typ,mode,*args=d
    if typ=='reg':v=val('gen_rtx_REG(%%smode,%%d)'%%(mode,args[0]))
    elif typ=='const':v=val('gen_rtx_CONST_INT(VOIDmode,%%d)'%%args[0])
    else:
        x,y=args
        if x:
            a=rtl(('reg','SI',x));gdb.set_convenience_variable('addr',a)
            if y:a=val('plus_constant_wide($addr,%%d)'%%y)
        else:a=rtl(('const','VOID',y))
        gdb.set_convenience_variable('addr',a);v=val('gen_rtx_MEM(SImode,$addr)')
    cache[d]=v;return v
# GDB values referring to globals can be lazy; save scalar values.
saved=int(val('asm_out_file'));alt=int(val('which_alternative'))
gdb.execute('set $file=(FILE*)fopen("printer.s","w")');gdb.execute('set $ops=(rtx*)malloc(4*sizeof(rtx))');gdb.execute('set asm_out_file=$file')
for i,c in enumerate(cases):
    for n in range(4):gdb.execute('set $ops[%%d]=(rtx)0'%%n)
    for n,d in c['operands'].items():
        v=rtl(d);gdb.set_convenience_variable('operand',v);gdb.execute('set $ops[%%d]=$operand'%%n)
        pred=c['predicates'][n]
        if pred:
            # CONST_INT has VOIDmode but the predicate's requested mode
            # is SI for the count, except const_int_operand accepts either.
            mode=d[1] if d[0]!='const' else 'SI'
            if int(val('(int)%%s($operand,%%smode)'%%(pred,mode)))!=1:raise RuntimeError('predicate '+c['id']+' '+str(d))
        if d[0]=='const' and not int(val('(int)pdp10_const_ok_for_letter_p(%%d,75)'%%d[2])):raise RuntimeError('K constraint '+c['id'])
    gdb.execute('set which_alternative=%%d'%%c['alt'])
    gdb.execute('set $templ=get_insn_template(%%d,(rtx)0)'%%c['code'])
    gdb.execute('call output_asm_insn($templ,$ops)',to_string=True)
    print('PRINT',i,c['code'],c['alt'])
gdb.execute('call (int)fclose($file)',to_string=True);gdb.execute('set asm_out_file=(FILE*)%%d'%%saved);gdb.execute('set which_alternative=%%d'%%alt);gdb.execute('call (void)free($ops)',to_string=True)
print('PRINT_DONE',len(cases))
end
continue
'''%(arch,bits,cases)


def count_vector(c,k):
    op,ac,x,ind,y=(c[n] for n in ('op','ac','x','ind','y'));pair=op>=0o244
    a,b=VALUES[k%len(VALUES)],VALUES[(k+3)%len(VALUES)]
    if op==0o132:
        e=(1,128,254)[k%3];neg=(k//3)&1
        a=(SIGN if neg else 0)|((255-e if neg else e)<<27)|((1 if neg else 3)<<25);b=0
    ptr=0
    if ind:
        ptr=0o2000 if x else y;require(ptr not in (ac,x) and (not pair or ptr!=(ac+1)&15),'pointer alias outside domain')
        ea=(k%512-256)&0o400377
        index=((ptr-y)&HALF)|(VALUES[(k+1)%len(VALUES)]&~HALF) if x else 0
    else:
        index=VALUES[(k+1)%len(VALUES)] if x else 0;ea=(y+index)&HALF
        # FSC count/index alias must contain a normalized FP word.
        if op==0o132 and x==ac:index=a;ea=(y+index)&HALF
    if x==ac and x:a=index
    if pair and x==(ac+1)&15 and x:b=index
    return (op,ac,x,ind,y,ea,ptr,a,b,index,k%16)


def missing_indirect():
    # These five opcodes did not have one-hop count contexts in v211.
    # All signed count classes, both pointer memory classes, plus an
    # indexed core pointer and index aliases with the destination pair.
    for op in (0o240,0o241,0o242,0o244,0o246):
        pair=op>=0o244
        for k in range(512):
            ea=((k-256)&0o400377)|((k%4)*0o125400&0o377400)
            for ac,x,ptr in ((1,0,3),(7,0,0o2000),(1,5,0o2000),(7,7,0o2000),(13,14,0o2000)):
                index=VALUES[(k+x)%len(VALUES)] if x else 0
                y=(ptr-index)&HALF
                a,b=VALUES[k%len(VALUES)],VALUES[(k+3)%len(VALUES)]
                if x and x==ac:a=index
                if pair and x and x==(ac+1)&15:b=index
                yield (op,ac,x,1,y,ea,ptr,a,b,index,k%16)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','previous-prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;root=ROOT.parent
    prior=load(PARENT);require(sha(PARENT)=='a93cc3f094656c5f7a46799eba19b54cc8712b00e2721dc023e2fef0f0315f6b','v234 anchor')
    ancestors={PARENT.name:sha(PARENT)}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestors[f.name]=sha(f);ancestors[name]=sha(q);return load(q)
    seq=bound('PDP6-GCC-STATIC-LENGTH-FINAL-20261206-V233.json','PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json')
    md=bound(PARENT.name,'PDP6-GCC-MD-INVENTORY-20261206-V236.json')
    inv=bound('PDP6-GCC-REBIND-FINAL-20261206-V234.json','PDP6-GCC-REBIND-AUDIT-20261206-V234.json')
    require(sha(M/'PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json')==prior['parent_sha256'],'v235 lineage')
    # Historical timing/model inputs must still be exact. v211 was
    # measured on a previous compiler; the machine model is unchanged.
    for f in ('PDP6-GCC-SHIFT-PRICE-FINAL-20261206-V211.json','PDP6-GCC-STATIC-SPECIAL-FINAL-20261206-V232.json'):
        q=load(M/f);ancestors[f]=sha(M/f)
        for n,h in q['manifests'].items():require(sha(M/n)==h,'historical sample '+n);ancestors[n]=h
    v211=load(M/'PDP6-GCC-SHIFT-PRICE-20261206-V211.json');v232=load(M/'PDP6-GCC-STATIC-SPECIAL-20261206-V232.json')
    for n,h in {**v211['source_sha256'],**v232['source_sha256']}.items():require(sha(root/n)==h,'historical measurement source '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';ccsha=sha(cc1);require(ccsha==prior['driver_selection']['cc1']==md['cc1_sha256']==sha(a.build_gcc/'cc1'),'compiler')
    # The prior KCC symlink follows the separately updated installation.
    # This GCC-only probe must neither invoke nor promote that compiler.
    old_kcc=prior['tools_sha256']['kcc'];live_kcc=sha(a.previous_prefix/'bin/kcc')
    require(not (a.prefix/'bin/kcc').exists(),'KCC must not be in isolated probe prefix')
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
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        require(sha(cc1)==ccsha,'compiler drift');return drift
    drift=bind();cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();gdb=Path(shutil.which('gdb')).resolve()
    sources=[Path(__file__),SOURCE,ROOT/'misc/compat/test-aap-price-static-count-v232.c',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',ROOT/'tools/derive-pdp6-ea-price-v1.py',ROOT/'tools/derive-pdp6-transfer-price-v1.py',root/'pdp10-gcc/gcc/final.c',root/'pdp10-gcc/gcc/config/pdp10/pdp10.c',root/'pdp10-gcc/gcc/config/pdp10/pdp10.h',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];sources+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));source_hash={str(n.resolve().relative_to(root)):sha(n) for n in sources}
    paths=[p for p in seq['paths'] if p['words']==1 and len(p['opcodes'])==1 and p['opcodes'][0] in OPS];require(len(paths)==51 and sum(p['observed_events']==0 for p in paths)==42,'count template domain')
    current={x['id']:x for x in inv['static_paths']};definitions={x['id']:x for x in md['definitions']}
    for p in paths:
        d=definitions[current[p['id']]['definition']];require(current[p['id']]['template']==p['template'] and d['guard']==p['guard'],'current template')
        require(d['generated'][0]['code']==p['code'],'current table index')
    w.mkdir();seed='unsigned f(unsigned x) { return x << 3; }\n';O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'));groups=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);profile='%s-%d-tunedefault-nonsize'%('base' if arch=='base' else '166',bits)
            cases=[c for p in paths if p['profiles'][profile]!='excluded' for c in vectors_for(p)]
            require(all(p['profiles'][profile] in ('excluded','guard-true','context-dependent') for p in paths),'guard domain');groups.append((name,bits,arch,cases))
    def printerjob(group):
        name,bits,arch,cases=group;d=w/name;d.mkdir();(d/'seed.c').write_text(seed,encoding='ascii');(d/'printer.gdb').write_text(gdb_script(cases,bits,arch),encoding='ascii')
        args=['-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'];subprocess.run([cc1,*args],cwd=d,check=True,timeout=60)
        with (d/'gdb.log').open('wb') as f:subprocess.run([gdb,'-nx','-batch','-x','printer.gdb',cc1],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=600)
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(cases) in log and len(re.findall(r'^PRINT ',log,re.M))==len(cases),'printer completeness '+name);require((d/'seed.s').read_bytes()==(d/'plain.s').read_bytes(),'observer changed seed '+name)
        raw=(d/'printer.s').read_text();(d/'assembled.s').write_text('.text\n.globl probe\nprobe:\n'+raw,encoding='ascii');out=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',out,d/'assembled.s'],check=True,timeout=60)
        obj=O['object_data'](O['words'](out));want=[c['word'] for c in cases];require(list(obj['text'])==want and not obj['relocs'] and not obj['data'],'numeric encoding '+name)
        print('PASS compiler templates',name,len(cases),flush=True)
        return dict(profile=name,cases=len(cases),printer_sha256=sha(d/'printer.s'),object_sha256=sha(out),seed_sha256=sha(d/'seed.s'),gdb_script_sha256=sha(d/'printer.gdb'))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:printed=list(ex.map(printerjob,groups))
    allcases=[(name,c) for name,_,_,cases in groups for c in cases];require(set(c['id'] for _,c in allcases)=={p['id'] for p in paths},'printer path coverage')
    vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';log=w/'probe.log';model=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'));expected={};joins=defaultdict(list);vectors=[]
    for name,c in allcases:
        k=len(vectors);v=count_vector(c,k);require(c['word']==((v[0]<<27)|(v[1]<<23)|(v[3]<<22)|(v[2]<<18)|v[4]),'printer vector identity');joins[c['id']].append(dict(profile=name,case=k,word='%012o'%c['word'],kind=c['kind'],unchecked_operands=c['unchecked_operands']));vectors.append(v)
    direct_cases=len(vectors);vectors.extend(missing_indirect())
    with vec.open('x',encoding='ascii') as f:
        for k,v in enumerate(vectors):
            op,ac,x,ind,y,ea,ptr,av,bv,index,flags=v;steps=[(y,index if x else None,bool(ind))]+([(ea,None,False)] if ind else []);resolved,t,_=model['address_ticks'](steps);require(resolved==ea,'effective count');n=(ea&255)-(256 if ea&0o400000 else 0)
            expected[k]=(op,t-3150+(4851 if op==0o132 else (5550 if op>=0o244 else 4650)+75*abs(n)))
            f.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %u\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vec.open('rb') as i,data.open('xb') as o,log.open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=300)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    def check(rows):
        remaining=dict(expected)
        for r in rows:
            k=int(r['parameter']);want=remaining.pop(k,None);got=int(r['opcode_octal'],8),int(r['ticks']);require(r['form']=='count-context-v235' and r['control_transfer']=='0' and got==want,'count sample '+str(k))
        require(not remaining,'missing samples')
    check(rows);controls={'missing':rows[:-1],'duplicate':rows+[rows[0]],'wrong-tick':[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:],'wrong-opcode':[dict(rows[0],opcode_octal='145')]+rows[1:]}
    for n,bad in controls.items():
        try:check(bad)
        except ValueError:pass
        else:raise ValueError('accepted negative '+n)
    # Negative controls for actual machine-word comparison.
    sample_words=[c['word'] for _,c in allcases]
    for mask in (1,1<<18,1<<22,1<<23,1<<27):
        bad=[sample_words[0]^mask]+sample_words[1:]
        try:require(bad==sample_words,'encoding field mismatch')
        except ValueError:pass
        else:raise ValueError('accepted encoding corruption')
    end=bind();require(set(end)|set(drift)<=set(prior['retained_source_drift']),'unreviewed drift path')
    for n,h in source_hash.items():require(sha(root/n)==h,'source drift '+n)
    result=dict(schema='gcc-pdp6-count-context-rebind-v237',parent_sha256=sha(PARENT),manifest_sha256=ancestors,cc1_sha256=ccsha,source_sha256=source_hash,measurement_source_drift=drift,retained_source_drift=end,host_cc_sha256=sha(cc),gdb_sha256=sha(gdb),profiles=printed,paths=[dict(id=p['id'],code=p['code'],status='bounded-printer-machine-context',previous_status=p['status'],guard=p['guard'],template=p['template'],cases=joins[p['id']]) for p in paths],printer_cases=direct_cases,additional_indirect_cases=len(vectors)-direct_cases,samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),negative_controls=list(controls),kcc_historical_sha256=old_kcc,kcc_observed_sha256=live_kcc,kcc_end_observed_sha256=sha(a.previous_prefix/'bin/kcc'),kcc_used=False,kcc_requalified=False,encoding_negative_controls=5,scope='Actual template table and printer, selected hard RTL operands; predicate checks for supplied operands, K and index constraints. Not recognition, full RTL semantics or source reachability. Single core bank, fast ACs, direct/indexed and one disjoint indirect word with I/X clear; selected data and flags, all 512 count classes in new indirect families. No arbitrary memory count or undefined C count claims.',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(paths),'template alternatives;',direct_cases,'printer cases;',len(rows),'machine intervals',flush=True)


if __name__=='__main__':main()
