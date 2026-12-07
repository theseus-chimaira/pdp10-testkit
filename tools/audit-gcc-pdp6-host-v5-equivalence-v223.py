#!/usr/bin/env python3
"""Verify source-bound V5 host equivalence to the v221 DAS binaries.

This is host evidence only; never infer native or whole-OS acceptance.
The V5 snapshot was rebuilt separately using the unchanged host recipes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V222.json'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','v221-work','v223-work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);require(sha(PARENT)=='8053097de5d7373b3a8597aafc87474eda6ff3e27370aef52c971c69cdc19beb','parent identity');w=a.v223_work;old=a.v221_work/'das-v221a';new=w/'das-v5-preview-v223';source=dict(prior['source_sha256']);changed={};hostsrc={}
    for n in ('das.c','das_native_runtime.h','Makefile','DAS.SIXMD','dxrcheck.c','dxrconvert.c','s6filter.c','s6text.c'):
        k='das/'+n;h=sha(new/n);require(sha(ROOT.parent/k)==h,'live snapshot drift '+k);hostsrc[k]=h
        if k not in source:
            require(sha(a.v221_work/'das-v221'/n)==h,'utility source drift '+n);continue
        oldh=source[k]
        if h!=oldh:
            d=prior['retained_source_drift'][k];repo,rel=k.split('/',1);blob=subprocess.check_output(['git','-C',str(ROOT.parent/repo),'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==oldh,'old committed source '+k);changed[k]=dict(previous_sha256=oldh,current_sha256=h,previous_commit=d['commit']);source[k]=h
    require(set(changed)=={'das/das.c','das/das_native_runtime.h','das/Makefile','das/DAS.SIXMD'},'V5 delta domain')
    pre={}
    for n,flags in (('das',[]),('das2',['-DDAS_PHASE2_PROGRAM'])):
        x,y=(subprocess.check_output(['cc','-DDAS_HOST',*flags,'-E','-P','das.c'],cwd=d) for d in (old,new));require(x==y==(w/(n+'-v5-preview-v223.i')).read_bytes()==(a.v221_work/(n+'-v221a.i')).read_bytes(),'host preprocessing '+n);pre[n]=hashlib.sha256(x).hexdigest()
    binaries={}
    for n in ('das','das2','dxrcheck','dxrconvert','s6filter','s6text'):
        h=sha(new/n);require(h==sha(a.v221_work/'das-v221'/n)==sha(a.v221_work/'das-repeat-v221'/n),'host binary '+n);binaries[n]=h
        if n in prior['tools_sha256']:require(sha(a.prefix/'bin'/n)==h==prior['tools_sha256'][n],'selected tool '+n)
    require((new/'pdp10-dec-none-as').is_symlink() and (new/'pdp10-dec-none-as').resolve()==(new/'das').resolve(),'assembler alias');build=w/'build-host-v5-preview-v223.log';fast=w/'fast-host-v5-v223.log';require('suite das: 16 executed, 16 passed, 0 failed' in fast.read_text(),'fast suite result');require('cc -O2 -DDAS_HOST -o das das.c' in build.read_text() and 'cc -O2 -DDAS_HOST -DDAS_PHASE2_PROGRAM -o das2 das.c' in build.read_text(),'host build recipes')
    drift={}
    for k,h in source.items():
        c=sha(ROOT.parent/k)
        if c==h:continue
        require(k=='DAIMOS/userland/Makefile','unbound source '+k);ref=prior['retained_source_drift'][k]['commit'];blob=subprocess.check_output(['git','-C',str(ROOT.parent/'DAIMOS'),'show',ref+':userland/Makefile']);require(hashlib.sha256(blob).hexdigest()==h,'old DSH Makefile');drift[k]=dict(commit=ref,retained_sha256=h,current_sha256=c)
    for k,h in hostsrc.items():require(sha(ROOT.parent/k)==h,'publication source drift '+k)
    report=dict(schema='gcc-pdp6-host-v5-equivalence-v223',parent_sha256=sha(PARENT),script_sha256=sha(Path(__file__)),source_sha256=source,host_source_sha256=hostsrc,changed_sources=changed,retained_source_drift=drift,host_preprocessed_sha256=pre,host_binary_sha256=binaries,build_log_sha256=sha(build),fast_log_sha256=sha(fast),fast_passed=16,current_das_requalified=True,native_das_requalified=False,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 6 byte-identical host binaries, both complete preprocessed sources, 16 fast checks')


if __name__=='__main__':main()
