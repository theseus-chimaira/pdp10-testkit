#!/usr/bin/env python3
"""Compare semantic content of the complete compiled GCC MD table.

The v248 carry change deduplicates operand records and relocates strings.
Compare referenced contents rather than treating raw pointer changes as
constraint changes. No equivalence of the entire host executable is
claimed; dynamic producers and concrete printer contexts have separate
evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import struct
import subprocess
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-REBIND-PARTIAL-20261207-V249.json'
ANCHOR='678f463a4b7c86f22fd43e0877a75d0836fad46b4f8749cea5bb05f366a35206'
E=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-elf-delta-v241.py'))
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-source-inventory-v230.py'))
sha,load,require=E['sha'],lambda p:json.loads(Path(p).read_text()),E['require']


def decode(binary):
    elf=E['Elf'](binary.read_bytes())
    symbols={}
    names={}
    for line in subprocess.check_output(['nm','-S','--defined-only',binary],
                                        text=True).splitlines():
        p=line.split()
        if len(p)!=4:
            continue
        address,size=int(p[0],16),int(p[1],16)
        symbols[p[3]]=(address,size)
        if p[2] in ('T','t','W','w'):
            names.setdefault(address,[]).append(p[3])
    base,size=symbols['insn_data']
    opbase,opsize=symbols['operand_data']
    require(size==563*40 and opsize%24==0,'table layout')
    def string(ptr):
        return elf.string(ptr).decode('ascii') if ptr else None
    def function(ptr):
        if not ptr:return []
        require(ptr in names,'unresolved function pointer %x'%ptr)
        return sorted(names[ptr])
    rows=[]
    for code in range(563):
        row=struct.unpack_from('<QQQQBBBB',elf.data,elf.offset(base+40*code))
        name,out,gen,op,nops,dups,alts,fmt=row
        require(fmt in (0,1,2,3),'output format')
        operands=[]
        if nops:
            require(opbase<=op and op+nops*24<=opbase+opsize and
                    (op-opbase)%24==0,'operand extent')
        for k in range(nops):
            pred,constraint,mode,strict,elim=struct.unpack_from(
                '<QQHBB',elf.data,elf.offset(op+24*k))
            operands.append(dict(predicate=function(pred),
                                 constraint=string(constraint),mode=mode,
                                 strict_low=strict,eliminable=elim))
        templates=[]
        if fmt in (1,2):
            templates=[string(out if fmt==1 else elf.pointer(out+8*a))
                       for a in range(1 if fmt==1 else alts)]
        rows.append(dict(code=code,name=string(name),generator=function(gen),
                         operands=operands,duplicates=dups,
                         alternatives=alts,format=fmt,templates=templates,
                         output_function=function(out) if fmt==3 else []))
    return rows,opsize//24


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-build','build','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    require(sha(PARENT)==ANCHOR,'v249 anchor')
    p=load(PARENT)
    oldname='PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'
    require(sha(M/oldname)==p['manifest_sha256'][oldname],'v240 anchor')
    old=load(M/oldname)
    require(sha(a.old_build/'cc1')==old['driver_selection']['cc1'] and
            sha(a.build/'cc1')==p['cc1_sha256'],'compiler hashes')
    for n,h in p['generated'].items():
        require(sha(a.build/n)==h and
                sha(a.old_build/n)==old['generated'][n],'generated '+n)
    for n in ('PDP6-GCC-MD-INVENTORY-20261206-V240.json',
              'PDP6-GCC-MD-INVENTORY-20261207-V248.json',
              'PDP6-GCC-REBIND-AUDIT-20261206-V241.json'):
        require(sha(M/n)==p['manifest_sha256'][n],'manifest '+n)
    omd=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V240.json')
    nmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V248.json')
    inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json')
    defs=lambda m:{g['code']:(r,g) for r in m['definitions']
                   for g in r.get('generated',[])}
    om,nm=defs(omd),defs(nmd)
    require(len(om)==len(nm)==563 and
            omd['actual_cc1_states']==nmd['actual_cc1_states'],
            'MD/profile domain')
    x,xops=decode(a.old_build/'cc1')
    y,yops=decode(a.build/'cc1')
    changed=[]
    for u,v in zip(x,y):
        code=u['code']
        require(code==v['code'],'table order')
        # Generated anonymous names include the source line number.
        # Check both labels against their own inventory before removing
        # this diagnostic-only difference from the semantic comparison.
        for r,md in ((u,om),(v,nm)):
            g=md[code][1]
            require(r['name']==g['name'],'MD name %d: %r != %r'%
                    (code,r['name'],g['name']))
            require(r['alternatives']==g['alternatives'] and
                    r['format']==g['output_format'] and
                    len(r['operands'])==g['operands'] and
                    r['duplicates']==g['duplicates'],'MD shape %d'%code)
        z=lambda r:{k:w for k,w in r.items() if k!='name'}
        if z(u)!=z(v):
            changed.append(code)
        if code not in (135,136):
            require(z(u)==z(v),'unexpected table delta %d'%code)
        else:
            require(u['format']==1 and u['alternatives']==1 and
                    v['format']==2 and v['alternatives']==2,
                    'carry alternatives')
            require(v['templates'][1]==u['templates'][0] and
                    v['templates'][0]==u['templates'][0].split('\n\t',1)[1],
                    'carry sequence delta')
            require([q['constraint'] for q in v['operands']][:3]==
                    ['=r,&r','0,r','rm,rm'],'carry constraints')
            for before,after in zip(u['operands'],v['operands']):
                require({k:z for k,z in before.items() if k!='constraint'}==
                        {k:z for k,z in after.items() if k!='constraint'},
                        'carry operand metadata')
    require(changed==[135,136],'expected carry delta')
    # Dynamic output and lowering bodies are checked at the actual
    # generated-source level, not promoted to semantic coverage.
    out=(a.build/'insn-output.c').read_text()
    emit=(a.build/'insn-emit.c').read_text()
    for r in inv['dynamic_roots']:
        require(hashlib.sha256(S['body'](out,'output_%d'%r['code']).encode(
            'ascii')).hexdigest()==r['generated_body_sha256'],'dynamic '+r['id'])
    for r in inv['lowering_roots']:
        require(hashlib.sha256(S['body'](emit,r['function']).encode(
            'ascii')).hexdigest()==r['body_sha256'],'lowering '+r['id'])
    result=dict(schema='gcc-pdp6-compiled-table-v250',parent_sha256=ANCHOR,
                cc1_sha256=p['cc1_sha256'],
                old_cc1_sha256=old['driver_selection']['cc1'],
                script_sha256=sha(__file__),rows=y,changed_codes=changed,
                old_operand_records=xops,new_operand_records=yops,
                compiled_rows=len(y),static_strings=sum(
                    len(r['templates']) for r in y),
                formats=dict(Counter(r['format'] for r in y)),
                dynamic_bodies_identical=len(inv['dynamic_roots']),
                lowering_bodies_identical=len(inv['lowering_roots']),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 563 compiled entries;',result['static_strings'],
          'static strings; only codes 135/136 changed; 125 dynamic / 104 lowering bodies')


if __name__=='__main__':main()
