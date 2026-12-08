#!/usr/bin/env python3
"""Reprint the repaired scalar guards and bind retained exact guest images."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-scalar-width-guards-v258.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-ledger-v256.py'))
sha,load,require=V['sha'],V['load'],V['require']
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
ANCHOR='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055'
REF=M/'PDP6-GCC-SCALAR-WIDTH-GUARDS-20261207-V258.json'
CHECKPOINT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT)
    for f in (REF,CHECKPOINT):require(sha(f)==p['manifest_sha256'][f.name],'ancestry '+f.name)
    prior=load(CHECKPOINT);old=load(REF)
    require(sha(REF)==prior['manifests'][REF.name] and old['cc1_sha256']==prior['cc1_sha256'],'old compiler')
    require(old['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-scalar-width-guards-v258.py'),'script identity')
    base=Path(prior['private_work'])/'width-guards-r3-v258'
    prefix=Path(p['private_prefix']);cc=prefix/V['LIB'];das=prefix/'bin/das'
    require(sha(cc)==p['cc1_sha256'] and sha(das)==p['tools_sha256']['das'],'tools')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    rows=V['cases']();require(rows==old['rows'],'domain')
    tasks={}
    profiles=[]
    for pr in old['profiles']:
        name=pr['profile'];arch,bits=name.split('-');src=base/name;d=w/name;d.mkdir()
        for f,k in (('probe.gdb','script_sha256'),('printer.s','printer_sha256'),('seed.s','seed_sha256'),('probe.dobj','object_sha256'),('gdb.log','log_sha256')):
            require(sha(src/f)==pr[k],'prior '+str(src/f))
        require((src/'probe.gdb').read_text()==V['script'](arch,int(bits),rows),'original generator')
        for f in ('probe.gdb','seed.c'):(d/f).write_bytes((src/f).read_bytes())
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%int(bits),'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        printed,words,prices=V['parse_print'](d,rows)
        require({str(k):v for k,v in prices.items()}==pr['prices'],'price delta')
        for f,k in (('printer.s','printer_sha256'),('seed.s','seed_sha256')):
            require(sha(d/f)==pr[k],'print identity')
        s=d/'wrapped.s';s.write_text('.text\n'+(d/'printer.s').read_text())
        obj=d/'probe.dobj';subprocess.run([das,'-c','-o',obj,s],env=env,check=True)
        data=V['O']['object_data'](V['O']['words'](obj))
        require(list(data['text'])==words and not data['relocs'] and not data['data'] and not data['bss'] and sha(obj)==pr['object_sha256'],'encoded words')
        profiles.append(dict(pr,log_sha256=sha(d/'gdb.log')))
        if arch=='pdp6':
            for code in (7,9):
                for n in range(27,36):
                    group=[f for c,seq in printed if c['code']==code and c['n']==n and c['volatile']==1 and (c['x']==0 or c['a']==14 and c['x']==14) for f in V['vectors'](c,seq)]
                    for i in range(0,len(group),100):tasks['%s-%d-%d-guest-%03d'%(name,code,n,i//100)]=(group[i:i+100],False)
                    tasks['%s-%d-%d-neg-000'%(name,code,n)]=(group[:1],True)
        print('PASS',name,len(printed),len(rows)-len(printed),flush=True)
    require(len(tasks)==len(old['guests']) and set(tasks)=={g['cell'] for g in old['guests']},'guest domain')
    for g in old['guests']:
        d=base/g['cell'];group,negative=tasks[g['cell']]
        require(g['checks']==len(group) and g['negative']==negative,'guest extent')
        require((d/'oracle.s').read_text()==V['V']['V']['harness'](group,negative) and sha(d/'oracle.s')==g['source_sha256'],'guest oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==g['objects'],'guest objects')
        A['checked_guest'](d,g,objs,{})
    result=dict(schema='gcc-pdp6-width-reprint-v261',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),source_report=REF.name,
                source_report_sha256=sha(REF),profiles=profiles,
                positive_controls=old['positive_controls'],negative_controls=old['negative_controls'],
                retained_guest_runs=old['guest_runs'],retained_positive_checks=old['positive_checks'],
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',result['positive_controls'],'valid',result['negative_controls'],'negative;',result['retained_guest_runs'],'retained guest outcomes')
if __name__=='__main__':main()
