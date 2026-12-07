#!/usr/bin/env python3
"""Reject AC0 index, mismatched tied input and invalid I/L constants."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-indexed-mask-semantics-v255.py'))
sha,load,require=V['sha'],V['load'],V['require']
PARENT,ANCHOR,LIB=V['PARENT'],V['ANCHOR'],V['LIB']


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT)
    require(sha(PARENT)==ANCHOR,'parent')
    inv=ROOT/'manifests/PDP6-GCC-MD-INVENTORY-20261207-V252.json'
    require(sha(inv)==p['manifest_sha256'][inv.name],'inventory')
    defs={g['code']:d for d in load(inv)['definitions'] for g in d.get('generated',[]) if g['code'] in V['SPEC']}
    cc=a.prefix/LIB;require(sha(cc)==p['cc1_sha256'],'compiler')
    rows=[]
    for code,d in sorted(defs.items()):
        ix,tied,lit=V['roles'](d)
        for kind in ('valid','ac0-index','wrong-tie')+(('bad-constant',) if lit is not None else ()):
            ops=V['values_for'](d,4,7,0)
            if kind=='ac0-index':ops[ix]=0
            elif kind=='wrong-tie':ops[tied]=5
            elif kind=='bad-constant':ops[lit]=262144 if d['alternatives'][0]['constraints'][str(lit)]=='I' else 1
            rows.append(dict(code=code,kind=kind,operands=ops,literal=lit,
                             rtl=V['expression'](V['MD']['parse'](d['source'])[0][2][0])))
    profiles=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            s=V['gdb_script'](arch,bits,rows)
            start=s.index('    if got!=c[')
            end=s.index("cmd('call (int)fclose",start)
            s=s[:start]+'''    ok=0
    actual=-1
    if got==c['code']:
        cmd('call extract_insn($i)')
        ok=int(v('(int)constrain_operands(1)'))
        actual=int(v('which_alternative'))
    accepted=got==c['code'] and ok and actual==0
    if bool(accepted)!=(c['kind']=='valid'):
        raise RuntimeError('constraint control '+str((k,c,got,ok,actual)))
    print('CASE',k,got,ok,actual)
'''+s[end:]
            (d/'probe.gdb').write_text(s)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            log=(d/'gdb.log').read_text()
            actual=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            require(len(actual)==len(rows) and 'DONE %d\n'%len(rows) in log and 'exited normally' in log,'complete '+name)
            require(all(x[0]==i and (x[1]==c['code'] and x[2]==1 and x[3]==0)==(c['kind']=='valid') for i,(x,c) in enumerate(zip(actual,rows))),'constraint results')
            profiles.append(dict(profile=name,observed=actual,script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log')))
            print('PASS',name,len(rows),flush=True)
    r=dict(schema='gcc-pdp6-indexed-mask-constraints-v255',parent_sha256=ANCHOR,
           cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,
           positive_controls=4*sum(x['kind']=='valid' for x in rows),
           negative_controls=4*sum(x['kind']!='valid' for x in rows),
           source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',r['positive_controls'],'positive and',r['negative_controls'],'negative strict controls')


if __name__=='__main__':main()
