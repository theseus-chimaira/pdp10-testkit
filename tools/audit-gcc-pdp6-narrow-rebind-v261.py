#!/usr/bin/env python3
"""Reprint the eight v258 narrow/EA witnesses with the repaired cc1."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import os

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-ledger-v256.py'))
sha,load,require=V['sha'],V['load'],V['require']
O=V['O'];CC='05c90a3705e0bdbd63c1807b64fb9b0f06f4f0a4e0733fd4345a03333b971009'
NARROW='a4ad21a48af90ad6c037707bf1dea0f249841849a808b3ced481d306b415d471'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-work','old-report','inventory','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(V['PARENT'])
    require(sha(V['PARENT'])==V['ANCHOR'] and sha(a.old_report)==NARROW,'ancestry')
    old=load(a.old_report);inv=load(a.inventory)
    require(old['cc1_sha256']==p['cc1_sha256'] and old['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'),'old report')
    cc=a.prefix/V['LIB'];require(sha(cc)==inv['cc1_sha256']==CC,'compiler')
    defs={(g['code'],alt['index']):d for d in inv['definitions'] for g in d.get('generated',[]) for alt in d.get('alternatives',[]) if (g['code'],alt['index']) in V['SPEC']}
    require(set(defs)==set(V['SPEC']),'definitions')
    proofs={(r['code'],r['alternative']):r for r in old['proofs']}
    for k,d in defs.items():
        r=proofs[k];want=V['proof'](d,*k)
        require(r['definition_sha256']==d['sha256'] and r['id']==d['alternatives'][k[1]]['id'] and want=={n:r[n] for n in want},'proof identity')
    rows=V['cases']();require(rows==old['rows'],'printer domain')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    profiles=[];tasks={}
    for r in old['profiles']:
        name=r['profile'];arch,bits=name.split('-');src=a.old_work/name;d=w/name;d.mkdir()
        A['checkfiles'](src,r,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        require((src/'probe.gdb').read_text()==V['script'](arch,int(bits),rows),'script replay')
        for f in ('probe.gdb','seed.c'):(d/f).write_bytes((src/f).read_bytes())
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%int(bits),'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(actual==[(i,c['code'],c['alt'],1) for i,c in enumerate(rows)]
                and 'DONE %d\n'%len(rows) in log and 'exited normally' in log,'current strict cases')
        require(sha(d/'seed.s')==sha(d/'plain.s')==r['seed_sha256']
                and sha(d/'printer.s')==r['printer_sha256'],'exact printer rebind')
        s=d/'wrapped.s';s.write_text('.text\n'+(d/'printer.s').read_text())
        obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,s],env=env,check=True)
        require(sha(obj)==r['object_sha256'],'exact object rebind')
        data=O['object_data'](O['words'](obj))
        require(list(data['text'])==[V['words'](c) for c in rows] and not data['relocs'] and not data['data'] and not data['bss'],'independent words')
        profiles.append(dict(r,log_sha256=sha(d/'gdb.log')))
        if arch!='pdp6':continue
        lines=(d/'printer.s').read_text().splitlines()
        for code,alt in sorted(defs):
            group=[f for c,seq in zip(rows,lines) if (c['code'],c['alt'])==(code,alt)
                   and (c['shape']!='mem' or c['volatile']==1) for f in V['vectors'](c,seq)]
            for i in range(0,len(group),100):tasks['%s-%d-%d-guest-%03d'%(name,code,alt,i//100)]=(name,code,alt,group[i:i+100],False)
            tasks['%s-%d-%d-neg-000'%(name,code,alt)]=(name,code,alt,group[:1],True)
        print('PASS current strict replay',name,flush=True)
    require(len(tasks)==len(old['guests'])==100 and {g['cell'] for g in old['guests']}==set(tasks),'guest domain')
    for g in old['guests']:
        d=a.old_work/g['cell'];name,code,alt,group,negative=tasks[g['cell']]
        require((g['profile'],g['code'],g['alternative'],g['negative'],g['checks'])==
                (name,code,alt,negative,len(group)),'guest identity')
        require((d/'oracle.s').read_text()==V['V']['harness'](group,negative) and sha(d/'oracle.s')==g['source_sha256'],'guest oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==g['objects'],'guest inputs')
        A['checked_guest'](d,g,objs,{})
    report=dict(schema='gcc-pdp6-narrow-rebind-v261',parent_sha256='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055',cc1_sha256=CC,
                old_cc1_sha256=p['cc1_sha256'],old_report_sha256=NARROW,inventory_sha256=sha(a.inventory),
                script_sha256=sha(__file__),proofs=old['proofs'],profiles=profiles,
                strict_cases=200,retained_guest_runs=200,retained_positive_checks=16800,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS eight narrow witnesses rebound; 200 retained guest outcomes')


if __name__=='__main__':main()
