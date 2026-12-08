#!/usr/bin/env python3
"""Measure retained images without recompiling or rerunning the test grid."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
sha,load,require=V['sha'],V['load'],V['require']
O=V['O']
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','new-prefix','old-report','new-report','old-work','new-work','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    parent=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    anchor='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
    require(sha(parent)==anchor,'parent')
    p=load(parent);old=load(a.old_report);new=load(a.new_report)
    require(old['fixture_sha256']==new['fixture_sha256'],'fixture')
    require(len(old['rows'])==len(new['rows'])==16,'grid')
    require(not old['wrong_result_cells'] and not new['wrong_result_cells'],'guest results')
    for prefix,r in ((a.old_prefix,old),(a.new_prefix,new)):
        require(sha(prefix/V['LIB'])==r['cc1_sha256'],'compiler')
        require(sha(prefix/'bin/pdp6-aap-batch-v1')==p['tools_sha256']['pdp6-aap-batch-v1'],'timing model')
    prior={r['cell']:r for r in old['rows']}
    def task(r):
        name=r['cell'];d=a.work/name;d.mkdir()
        results={}
        for tag,base,prefix,q in (('old',a.old_work,a.old_prefix,prior[name]),('new',a.new_work,a.new_prefix,r)):
            src=base/name
            for f,k in (('oracle.c','input_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('aap.log','aap_log_sha256')):
                require(sha(src/f)==q[k],'artifact '+name+' '+f)
            req=src/'batch-v196.txt'
            require(req.read_text().splitlines()[1]==str(src/'guest.dxr'),'request image')
            env=dict(os.environ,P10PERF_AAP_V3='1',PDP10_PREFIX=str(prefix))
            env.pop('P10_AAP_INTERLEAVE_V1',None)
            log=d/(tag+'.log')
            with log.open('xb') as f:
                subprocess.run([prefix/'bin/pdp6-aap-batch-v1',req],stdout=f,stderr=subprocess.STDOUT,env=env,check=True,timeout=120)
            t=log.read_text()
            m=re.search(r'^P10PERF_V3 (\w+) (\d+) (\d+)$',t,re.M)
            st=re.search(r'^P10PERF_STACK_V3 (\d+) (\d+)$',t,re.M)
            require(m is not None and st is not None and 'P10PERF_END_V1' in t,'perf record')
            require(all(l in t.splitlines() for l in (src/'aap.log').read_text().splitlines()),'perf result')
            obj=O['object_data'](O['words'](src/'oracle.dobj'))
            image=O['words'](src/'guest.dxr')
            results[tag]=dict(model=m[1],intervals=int(m[2]),ticks=int(m[3]),stack_capacity=int(st[1]),stack_peak=int(st[2]),text=len(obj['text']),data=len(obj['data']),bss=obj['bss'],linked_initialized=image[1]>>18,linked_bss=image[1]&0o177777,log_sha256=sha(log))
        require(results['old']['model']==results['new']['model'],'model identity')
        return dict(cell=name,**results)
    def collect(r):
        try:return task(r),None
        except Exception as exc:return None,dict(cell=r['cell'],error=str(exc))
    with ThreadPoolExecutor(max_workers=4) as ex:outcomes=list(ex.map(collect,new['rows']))
    rows=[r for r,e in outcomes if r is not None];errors=[e for r,e in outcomes if e is not None]
    report=dict(schema='gcc-pdp6-loadhi-cost-v262',parent_sha256=anchor,script_sha256=sha(__file__),old_report_sha256=sha(a.old_report),new_report_sha256=sha(a.new_report),rows=rows,errors=errors,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    for r in rows:
        print(r['cell'],[(k,r['old'][k],r['new'][k]) for k in ('text','linked_initialized','stack_peak','ticks')])
    print('COMPLETE',len(rows),'cells;',len(errors),'errors')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
