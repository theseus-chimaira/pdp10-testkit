#!/usr/bin/env python3
"""Verify the v233 injections and retained observer artifacts.

Bind every observer image to the current v253 image replay.
The qualified V8 host snapshot remains the subject.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
sha,require,guest=V['sha'],V['require'],V['guest']


def load(p):return json.loads(p.read_text())


def addresses(p):return {s:int(v,8) for s,v in (l.split() for l in p.read_text().splitlines())}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','frame-work','run','report','observer-work','image-report','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);r=load(a.report);ar=a.artifact_root
    require(sha(PARENT)=='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055','v227 anchor')
    require(r['parent_sha256']==sha(PARENT) and r['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-injection-rebind-v261.py'),'report identity')
    require(r['source_sha256']==prior['source_sha256'] and r['tools_sha256']==prior['tools_sha256'] and r['archive_sha256']==prior['archive_sha256'],'parent identity')
    for n,h in r['manifest_sha256'].items():require(sha(M/n)==h,'retained manifest '+n)
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent manifest '+n)
    def sources():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);require(hashlib.sha256(subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        return drift
    drift=sources();lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin';require(sha(lib/'cc1')==r['cc1_sha256']==prior['driver_selection']['cc1'],'cc1')
    for n,h in prior['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    pf=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json';require(sha(pf)=='651eee63167c01659740ec5328489636f93009b8fa61e3aa3af88277f184f032','v226 parent');p226=load(pf)
    hfile=M/'PDP6-GCC-NATURAL-REBIND-20261206-V226.json';require(sha(hfile)==p226['manifests'][hfile.name],'natural report hash');host=load(hfile);require(host['cc1_sha256']==p226['driver_selection']['cc1'] and host['identical']==924 and host['changed']==0,'current natural binding')
    cells={x['cell']:x for x in host['rows']};require(len(cells)==924,'host cells')
    current=load(a.image_report);require(current['parent_sha256']==sha(PARENT) and current['cc1_sha256']==r['cc1_sha256'] and current['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-image-forms-v261.py'),'current image audit')
    actual={x['cell']:x for x in current['natural']};require(set(actual)==set(cells),'current image domain')
    for n,x in actual.items():
        if not x['changed']:require(all(x[k]==cells[n][k] for k in ('assembly_sha256','object_sha256','image_sha256','map_sha256','selected')),'current image '+n)
    require(sum(x['changed'] for x in actual.values())==12,'changed cells')
    pf=M/'PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V222.json';require(sha(pf)=='8053097de5d7373b3a8597aafc87474eda6ff3e27370aef52c971c69cdc19beb','v222 anchor');p222=load(pf)
    oldreport=M/'PDP6-GCC-OBSERVER-REBIND-20261206-V222.json';require(sha(oldreport)==p222['manifests'][oldreport.name],'observer report');retained=load(oldreport)
    for n,h in retained['manifest_sha256'].items():require(sha(M/n)==h,'observer ancestry '+n)
    observer_dirs={'scalar':'gcc-packed-scalar-v202.KLHQL5us/watch-v202a-r2','wide':'gcc-packed-width-v203.iNo9d35x/watch-v203a','sc':'gcc-packed-sc-v205.BqNSuPN2/grid-v205/observer','root':'gcc-sc-static-v206.9FO7K1gx/grid-v206/observer'}
    for tag,model in retained['observer_models'].items():
        obs=ar/observer_dirs[tag];exe=obs/('pdp6-aap-watch-v206' if tag=='root' else 'pdp6-aap-watch-v202');adapter=obs/('batch-watch-v206.c' if tag=='root' else 'batch-watch-v202.c')
        for n,h in model['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer source '+n)
        for f,k in ((exe,'observer_sha256'),(adapter,'adapter_sha256'),(obs/'apr-batch-core-v1.c','generated_cpu_sha256')):require(sha(f)==model[k],'observer identity '+str(f))
    scan=load(M/'PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json');ss={x['cell']:x for x in scan['natural_rows']};changed=load(M/'PDP6-GCC-FRAME-REPAIR-REPLAY-20261206-V220B.json');cc={x['cell']:x for x in changed['rows']}
    # Verify both the fresh trace bytes and the retained exact image/map
    # against the independent v221 linker replay, not assembly alone.
    configs={
      'scalar':('test-gcc-pdp6-packed-transactions-v202.py','gcc-packed-scalar-v202.KLHQL5us/watch-v202a-r2'),
      'wide':('test-gcc-pdp6-packed-wide-transactions-v203.py','gcc-packed-width-v203.iNo9d35x/watch-v203a'),
      'sc':('test-gcc-pdp6-sc-transactions-v205.py',None),
      'root':('test-gcc-pdp6-sc-root-transactions-v206.py',None)}
    mods={k:runpy.run_path(str(ROOT/'tools'/v[0])) for k,v in configs.items()};negative=0
    root_variants={'sc-root-%s-%d-%s-%s'%(q['kind'],q['bits'],q['arch'],q['opt']):q['kind'] for q in load(M/'PDP6-GCC-SC-ROOT-TRANSACTIONS-20261206-V206.json')['rows']}
    require(len(root_variants)==48,'root variant domain')
    rows=[]
    for x in retained['transactions']:
        name=x['cell'];require(not actual[name]['changed'],'changed observer image');tag=x['kind'];s=ss[name];old=Path(s['origin']);d=a.frame_work/'changed-v220b'/name if x['fresh'] else old
        require(x['fresh']==(name in cc) and x['fresh']!=s['identical'],'change classification '+name)
        require(sha(d/'guest.dxr')==x['image_sha256']==cells[name]['image_sha256'] and sha(d/'guest.map')==cells[name]['map_sha256'],'current image/map '+name)
        profile='%d-%s-%s'%(s['bits'],s['arch'],s['opt']);base=configs[tag][1]
        log=a.observer_work/(name+'.watch.log') if x['fresh'] else ar/base/('candidate-'+profile+'.log') if base else old/'watch.log'
        require(sha(log)==x['trace_sha256'],'trace '+name)
        args=(False,) if tag in ('scalar','sc') else (root_variants[name],) if tag=='root' else ()
        inspect=mods[tag]['inspect'];addr=addresses(d/'guest.map');require(json.loads(json.dumps(inspect(log,addr,*args)))==x['groups'],'request contract '+name)
        if tag=='sc':
            try:inspect(old/'watch-negative.log',addr,False)
            except ValueError:negative+=1
            else:raise ValueError('negative accepted '+name)
        rows.append(dict(x,fresh=False,previously_fresh=x['fresh'],map_sha256=sha(d/'guest.map')))
    require(len({x['cell'] for x in rows})==96 and sum(len(x['groups']) for x in rows)==1536 and negative==16,'observer domain')
    # The original scalar control must still exhibit its extra read;
    # the two historical wide-field controls must still report failure.
    old=ar/configs['scalar'][1]/'old-71-pdp6-O2';control=load(M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['old_control'];addr=addresses(old/'guest.map')
    for n,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256'),('watch.log','log_sha256')):require(sha(old/n)==control[k],'old scalar control '+n)
    require(json.loads(json.dumps(mods['scalar']['inspect'](old/'watch.log',addr,True)))==control['groups'],'old extra-read contract')
    try:mods['scalar']['inspect'](old/'watch.log',addr,False)
    except ValueError:pass
    else:raise ValueError('old extra read accepted')
    require(guest(bin,old,addr,{},(0,0),True)=={k:control[k] for k in ('aap_log_sha256','simh_log_sha256')},'old scalar guest')
    for c in load(M/'PDP6-GCC-PACKED-WIDE-TRANSACTIONS-20261206-V203A.json')['old_controls']:
        d=ar/configs['wide'][1]/('old-%d-pdp6-O2'%c['bits']);addr=addresses(d/'guest.map')
        for n,k in (('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(d/n)==c[k],'old wide control '+n)
        require(tuple(c['expected'])==(1,3) and guest(bin,d,addr,{},(1,3),True)=={k:c[k] for k in ('aap_log_sha256','simh_log_sha256')},'old wide negative result')
    for x in r['injections']:
        d=a.run/x['configuration'];require(sha(d/'gdb.log')==x['gdb_log_sha256'],'injection log');t=(d/'gdb.log').read_text();require('exited normally' in t and ('INJECT_DONE %d'%x['witnesses']) in t and t.count('\nINJECT ')==x['witnesses'],'injection count')
        for n,h in x['assembly_sha256'].items():require(sha(d/n)==h,'injection asm')
        require(sha(d/'guest.dxr')==x['image_sha256'] and sha(d/'guest.map')==x['map_sha256'],'injection image/map')
    require(len({x['configuration'] for x in r['injections']})==24 and sum(x['witnesses'] for x in r['injections'])==864,'injection domain')
    require(sources()==drift,'source change during verification')
    out=dict(schema='gcc-pdp6-observer-verification-v261',image_report_sha256=sha(a.image_report),cc1_sha256=sha(lib/'cc1'),natural_report_sha256=sha(hfile),retained_observer_report_sha256=sha(oldreport),transactions=rows,marked_intervals=1536,retained_observer_runs=96,fresh_observer_runs=0,parent_sha256=sha(PARENT),report_sha256=sha(a.report),script_sha256=sha(Path(__file__)),retained_source_drift=drift,exact_image_map_bindings=96,injection_configurations=24,injection_witnesses=864,old_extra_read_rejected=True,wide_negative_guest_results=4,sc_negative_traces=16,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 96 current image/map bindings; 864 injection witnesses; all retained negative controls')


if __name__=='__main__':main()
