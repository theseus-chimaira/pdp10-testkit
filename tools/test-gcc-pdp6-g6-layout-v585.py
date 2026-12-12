#!/usr/bin/env python3
"""G6 physical layout acceptance with independent DOBJ/DXR word oracle.

Use the existing target guest and linker replay helpers. Derive expected
word contents from explicit 9/18/36-bit ABI coordinates, not from compiler
offsets or from reading the C object through generated loads.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
G5 = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-g5-control-v581.py'))
C,G = G5['C'],G5['G']
sha,require = C['sha'],C['require']
O = C['O']
chars = runpy.run_path(str(ROOT/'tools/check-gcc-native-record-layout-v1.py'))['chars']
SOURCE = ROOT/'tests/semantic/regression/gcc-pdp6-g6-layout-v585.c'
MASK = (1<<36)-1
HALF = (1<<18)-1
BASE = 0o1000
REQUIREMENTS = ['initialized char array','initialized short array',
                'initialized mixed struct','initialized packed struct',
                'zero-initialized global data','const data','string table',
                'array of structs with char fields','array of packed structs']
PARENTS = {
    'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json':
        'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4',
    'PDP6-GCC-PHASE-G5-ACCEPTANCE-20261209-V584.json':
        '6c7a1ab0bfccfa957d6e6a66f7b4a40850142b5bf573fed94feba4dc6f362d29',
}


def symbol(name):
    return 'g6_'+name+'_v585'


def pack(values,width):
    """High-to-low fields in a 36-bit word, with zero final padding."""
    per = 36//width
    m = (1<<width)-1
    return [sum((v&m)<<(36-width*(j+1)) for j,v in enumerate(values[i:i+per]))
            for i in range(0,len(values),per)]


def record(a,b,c,d,e):
    return [a,b,c,d>>9,d&511,e]


def expected_words():
    # Normal record: char at 0, short at 18, full word at 36,
    # trailing char at 72, total extent rounded to 108 bits.
    # Packed record: consecutive 9,9,9,18,9 bits, 54-bit stride.
    return {
        symbol('chars'): pack([-256,-1,0,1,255,-17,127,0,0],9),
        symbol('shorts'): pack([-131072,-1,0,131071,-17,0o12345,0],18),
        symbol('mixed'): [chars(0o401)|(-0o12345&HALF),0o123456701234,chars(0o777)],
        symbol('packed'): pack(record(1,2,3,0o765432,4),9),
        symbol('const'): [0,MASK,1<<35],
        symbol('text_a'): pack(list(map(ord,'ABCDE'))+[0],9),
        symbol('text_b'): pack(list(map(ord,'12345678'))+[0],9),
        symbol('native'): [chars(i,i+1,i+2) for i in (1,4,7,10)],
        symbol('packed_array'): pack(record(1,2,3,0o123456,4)+
                                    record(5,6,7,0o654321,8)+
                                    record(9,10,11,0o777777,12),9),
    }


TABLE = [(symbol('text_a'),0),(symbol('text_a'),3),
         (symbol('text_b'),4),(symbol('text_b'),7),(symbol('text_b'),8)]
BSS = {symbol('zero_chars'):3,symbol('zero_shorts'):3,
       symbol('zero_mixed'):6,'fail_id':1}


def physical(obj,words,addr,base=BASE):
    """Return all independent layout findings, not just the first mismatch."""
    syms={n:(s,v) for n,k,s,v in obj['symbols'] if k==1}
    sections={1:obj['text'],2:obj['data']}
    image=words[3:3+(words[1]>>18)]
    end=len(image)+(words[1]&HALF)
    errors=[]
    extents={}
    checked=Counter()
    def check(ok,message):
        if not ok:errors.append(message)
    def extent(n,length,allowed):
        sec,off=syms[n]
        check(sec in allowed,'section '+n+' '+str(sec))
        check(off>=0 and off+length<=(len(sections[sec]) if sec in sections else obj['bss']),
              'extent '+n)
        extents[n]=(sec,off,length)
        return sec,off
    rels={}
    for s,t,d,off,i,add in obj['relocs']:
        rels.setdefault((s,off),[]).append((t,d,i,add))
    for n,expected in expected_words().items():
        sec,off=extent(n,len(expected),(1,2) if n in (symbol('const'),symbol('text_a'),symbol('text_b')) else (2,))
        raw=list(sections[sec][off:off+len(expected)])
        linked=list(image[addr[n]-base:addr[n]-base+len(expected)])
        check(raw==expected,'DOBJ '+n+' expected '+str([oct(x) for x in expected])+' got '+str([oct(x) for x in raw]))
        check(linked==expected,'DXR '+n)
        check(not any((sec,off+i) in rels for i in range(len(expected))),'unexpected relocation '+n)
        checked['initialized_words']+=len(expected)
    n=symbol('table')
    sec,off=extent(n,len(TABLE),(2,))
    for i,(target,byte) in enumerate(TABLE):
        ts,to=syms[target]
        wordoff=byte//4
        selector=((27-9*(byte%4))<<30)|(9<<24)
        raw=sections[sec][off+i]
        check(raw==selector,'table selector/raw '+str(i))
        records=rels.get((sec,off+i),[])
        check(len(records)==1,'table relocation count '+str(i))
        if len(records)==1:
            typ,dst,sym,add=records[0]
            direct=typ==1 and dst==ts and add==to+wordoff
            symbolic=typ==2 and obj['symbols'][sym-1][0]==target and add==wordoff
            check(direct or symbolic,'table relocation target '+str(i))
        check(image[addr[n]-base+i]==selector|(addr[target]+wordoff),'linked byte pointer '+str(i))
        checked['pointer_words']+=1
    for n,size in BSS.items():
        sec,off=extent(n,size,(3,))
        check(len(image)<=addr[n]-base and addr[n]-base+size<=end,'linked BSS '+n)
        checked['bss_words']+=size
    for sec in (1,2,3):
        spans=sorted((off,length,n) for n,(s,off,length) in extents.items() if s==sec)
        for (off,length,n),(nxt,_,other) in zip(spans,spans[1:]):
            check(off+length<=nxt,'overlap '+n+' '+other)
        # All DATA and BSS belong to the named test objects. No duplicate
        # padding or unnoticed reservation may inflate those sections.
        if sec in (2,3):
            cursor=0
            for off,length,n in spans:
                check(off==cursor,'extra reservation before '+n)
                cursor=off+length
            check(cursor==(len(sections[sec]) if sec==2 else obj['bss']),'extra section tail '+str(sec))
    return dict(counts=dict(checked),extents={n:list(v) for n,v in extents.items()},errors=errors)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();w=a.work;w.mkdir()
    prefix=a.prefix.resolve();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    parents=[]
    for n,h in PARENTS.items():
        require(sha(M/n)==h,'parent '+n)
        parents.append(json.loads((M/n).read_text()))
    dep,g5=parents
    require(g5['g5_control_flow_complete'] and g5['bounded_g5_reference_review_complete'],'G5')
    for base,files in ((prefix,dep['installed_files']),(ROOT.parent/'pdp10-gcc',dep['source_sha256'])):
        for n,h in files.items():require(sha(base/n)==h,'identity '+n)
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(lib/'cc1').resolve(),'driver cc1')
    inputs=[SOURCE,Path(__file__),C['CRT'],ROOT/'support/abort-v1.s',
            ROOT/'tools/test-gcc-pdp6-g5-control-v581.py',
            ROOT/'tools/check-gcc-native-record-layout-v1.py',
            ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py',
            ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py']
    sources={str(f.relative_to(ROOT)):sha(f) for f in inputs}
    tools={n:sha(bin/n) for n in ('das','dlink','dxrconvert','pdp6','pdp6-aap-batch-v1')}
    crt,abort=w/'crt.dobj',w/'abort.dobj'
    for f,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        C['L']['run']([bin/'das','-F','-C','-O',f,src],w/(f.stem+'.log'),env)
    def task(profile):
        arch,bits,opt=profile;d=w/('%s-%d-%s'%profile);d.mkdir()
        r=dict(profile=d.name,status='FAIL',arch=arch,bits=bits,opt=opt,errors=[])
        try:
            asm,obj=d/'test.s',d/'test.dobj'
            C['L']['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,
                         '-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding','-S',SOURCE,'-o',asm],d/'compile.log',env)
            C['L']['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env)
            raw='raw72/' if bits==72 else ''
            names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
            roots=[crt,obj,abort];arcs={n:O['archive'](lib/n) for n in names}
            C['L']['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                           '-M',d/'guest.map',*roots,*[lib/n for n in names]],d/'link.log',env)
            addr,link=C['replay'](roots,arcs,d,(),False)
            r.update(assembly_sha256=sha(asm),object_sha256=sha(obj),**link)
            try:
                r['layout']=physical(O['object_data'](O['words'](obj)),O['words'](d/'guest.dxr'),addr)
                r['errors'].extend(r['layout']['errors'])
            except Exception as exc:r['errors'].append('layout oracle '+str(exc))
            # The guest result is checked even when an independent
            # physical check fails, so both types of evidence survive.
            try:
                r.update(G['guest'](bin,d,addr,env,(0,0),False))
                r['guest_pass']=True
            except Exception as exc:r['errors'].append('guest '+str(exc));r['guest_pass']=False
            if not r['errors']:r.update(status='PASS',requirements=REQUIREMENTS)
        except Exception as exc:r['errors'].append(str(exc))
        if r['errors']:
            for n in ('compile.log','assemble.log','link.log','aap.log','simh.log'):
                f=d/n
                if f.exists():r[n]=f.read_text(errors='replace')[-1000:]
        print(d.name,r['status'],r['errors'][:3],flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(task,itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os'))))
    for n,h in sources.items():require(sha(ROOT/n)==h,'source drift '+n)
    for n,h in tools.items():require(sha(bin/n)==h,'tool drift '+n)
    counts=Counter()
    for r in rows:
        if 'layout' in r:counts.update(r['layout']['counts'])
    report=dict(schema='gcc-pdp6-g6-layout-v585',parents=PARENTS,compiler_sha256=dep['compiler_sha256'],
                source_commit=dep['source_commit'],work=str(w),source_sha256=sources,tool_sha256=tools,
                rows=rows,profiles=len(rows),passed=sum(r['status']=='PASS' for r in rows),
                requirements=REQUIREMENTS,physical_counts=dict(counts),
                scope='G6 fixed local 9-bit char/18-bit short/36-bit word ABI; native and packed record initializers, BSS extent, const data and RH18 local pointer relocations. Both CPU profiles, integer ABIs and four opt levels, AAP/SIMH. No general ABI or full G7 acceptance.',
                source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('G6',report['passed'],'/',len(rows),dict(counts),flush=True)

if __name__=='__main__':main()
