#!/usr/bin/env python3
"""Rebind historical no-library guest witnesses to exact current printers.

Link the hash-bound roots with live DLINK, independently reconstruct the
complete image/map, verify both model identities and result markers.
Retain outcomes only for byte-identical complete images and maps.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-replay-v458.py'))
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-tail-v309.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
sha,require,load=R['sha'],R['require'],R['load']
C=G['C']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','context','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();w=a.work;prefix=a.prefix.resolve();bin=prefix/'bin';outdir=w/'guest-rebind';outdir.mkdir()
    parents=[]
    for name,h in R['ANCHORS'].items():require(sha(M/name)==h,'parent '+name);parents.append(load(M/name))
    old,inst=parents;base=Path(old['private_work'])
    mf=M/'PDP6-GCC-PHASE-G-CONTEXT-20261209-V464.json'
    require(sha(mf)=='3cd5a60aebd7d71a271100bbd7c9651a490882ed87e726ccc14bdfc931d6e8c2','context manifest')
    anchor=load(mf);require(Path(anchor['work'])==a.context,'context work')
    for n in ('acceptance-v463','static-v458','integer-v460'):
        r=anchor['reports'][n];require(sha(Path(r['path']))==r['sha256'],'context '+n)
    join=load(a.context/'acceptance-v463.json')
    require(join['static_context_dispositions']=={'bounded_current_observation':440,'retired_guard':4,'source_disposition':5,'retired_DIV_negative':1},'current path join')
    def bind():
        for k,h in inst['files'].items():require(sha(prefix/k)==h,'installed drift '+k)
        for k,h in inst['tool_sha256'].items():
            if k!='kcc':require(sha(bin/k)==h,'tool drift '+k)
    bind()
    replay=load(a.context/'static-v458.json')
    profiles={(r['domain'],r['family'],r['profile']):r for r in replay['rows']}
    for r in replay['rows']:
        if r['domain']=='strict':continue
        d=a.context/'static-v458'/r['domain']/r['family']/r['profile']
        require(r['status']=='PASS_EXACT' and sha(d/'gdb.log')==r['log_sha256'],'current printer')
        if r['domain']=='tail':require(sha(d/'printer.s')==r['printer_sha256'],'tail printer')
        else:
            for f,h in r['sequence_sha256'].items():require(sha(d/f)==h,'focused sequence')
    p261=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json';require(sha(p261)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','historical tool ledger');hist=load(p261)
    for k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):require(sha(bin/k)==hist['tools_sha256'][k],'historical model identity '+k)
    def oldreport(name):
        f=base/name;require(sha(f)==old['reports'][name],'old report '+name);return load(f)
    tail=oldreport('tail-v309.json');evidence=oldreport('tail-evidence-v309.json');focused=oldreport('focused-r2-v309.json');require(evidence['replay_report_sha256']==old['reports']['tail-v309.json'],'prior tail proof')
    erows={(r['family'],r['cell']):r for r in evidence['rows']};jobs=[]
    for family,(name,folder) in V['SPECS'].items():
        require(sha(M/name)==tail['historical_reports'][family],'historical '+name)
        for g in load(M/name)['guests']:
            if family=='carry' and not g['profile'].startswith('new-'):continue
            if family=='div' and g['tag']!='new':continue
            cell='new-'+g['arch']+'-all' if family=='div' else g['cell'];q=erows[family,cell];require(q['expected']==g['expected'] and all(g[k]==h for k,h in q['artifacts'].items()),'tail evidence binding');jobs.append(('tail',family,cell,Path.home()/'tmp'/folder/cell,g,g['expected']))
    p295=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json';require(sha(p295)=='c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b','focused historical manifest');v295=load(p295);frows={(r['family'],r['cell']):r for r in focused['guests']}
    for family in ('subreg-v265-current','subreg-v266-current'):
        f=Path(v295['private_work'])/(family+'.json');require(sha(f)==v295['reports'][f.name],'focused original report')
        for g in load(f)['guests']:
            q=frows[family,g['cell']];require(q['status']=='RETAINED_IDENTITY' and q['image_sha256']==g['image_sha256'] and q['negative']==g['negative'],'focused evidence');require(g['status']=='pass','focused guest status');jobs.append(('focused',family,g['cell'],Path(v295['private_work'])/family/g['cell'],g,[1,1] if g['negative'] else [0,0]))
    require(Counter(j[0] for j in jobs)=={'tail':448,'focused':138},'guest extent')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(k,None)
    def task(j):
        domain,family,cell,prior,g,expected=j;d=outdir/domain/family/cell;d.mkdir(parents=True)
        for f,k in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(prior/f)==g[k],'old artifact '+str(prior/f))
        roots=[prior/('%d.dobj'%i) for i in range(len(g['objects']))];require([sha(f) for f in roots]==g['objects'] and not g.get('selected',[]),'no-library roots');addr,link=C['replay'](roots,{},prior,(),False);require(not link['selected'],'unexpected provider');G['verify_logs'](prior,addr,('aap.log','simh.log'),expected,[g['aap_log_sha256'],g['simh_log_sha256']])
        # Reassemble the exact frozen source and compare both roots.
        fresh=[]
        for i,source in enumerate((ROOT/'support/crt0-upstream-v1.s',prior/'oracle.s')):
            obj=d/('%d.dobj'%i)
            with (d/('%d-as.log'%i)).open('wb') as log:
                subprocess.run([bin/'das','-c','-o',obj,source],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            fresh.append(obj)
        require([sha(f) for f in fresh]==g['objects'],'reassembled roots '+cell)
        roots=fresh
        # These historical roots declare their own ABI where needed.
        abi=72 if '-72-' in cell or '-72-' in g.get('profile','')+'-' else 71
        cmd=[bin/'dlink','--integer-abi=%d'%abi,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots]
        with (d/'link.log').open('wb') as log:subprocess.run(list(map(str,cmd)),env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
        _,current=C['replay'](roots,{},d,(),False);require(current==link,'live link differs '+cell)
        return dict(domain=domain,family=family,cell=cell,expected=expected,checks=g.get('checks',g.get('cases',0)),source_sha256=g['source_sha256'],object_sha256=g['objects'],image_sha256=current['image_sha256'],map_sha256=current['map_sha256'],aap_log_sha256=g['aap_log_sha256'],simh_log_sha256=g['simh_log_sha256'],status='RETAINED_IDENTITY')
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):
            rows.append(r)
            if len(rows)%100==0:print(len(rows),'/',len(jobs),flush=True)
    require(len(rows)==586,'guest result extent')
    bind()
    report=dict(schema='gcc-pdp6-static-guests-v465',script_sha256=sha(__file__),joins_sha256=sha(a.context/'acceptance-v463.json'),compiler_sha256=inst['compiler_sha256'],rows=rows,retained_model_runs=1172,negative_model_runs=2*sum(r['expected']!=[0,0] for r in rows),positive_checks=2*sum(r['checks'] for r in rows if r['expected']==[0,0]),fresh_model_runs=0)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('586 live link identities, 1172 retained model outcomes',flush=True)

if __name__=='__main__':main()
