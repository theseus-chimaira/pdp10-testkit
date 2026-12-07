#!/usr/bin/env python3
"""Verify source-bound V8 host equivalence to the qualified V5 DAS binaries.

This is host evidence only; never infer native or whole-OS acceptance.
The V8 snapshot was rebuilt separately using the unchanged host recipes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V228.json'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','v223-work','v229-work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);require(sha(PARENT)=='53235d24ed294341944ede26d172284ca461ecb5ea57bc84f613891103edea91','parent identity');w=a.v229_work;old=a.v223_work/'das-v5-preview-v223';new=w/'das-v8-preview-v229';source=dict(prior['source_sha256']);changed={};hostsrc={}
    pf=M/'PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V223.json';require(sha(pf)=='edcfc6590685bfd496723532eff88b08d8249504260ae8ae695337cb62096c40','v223 anchor');p223=load(pf)
    q=M/'PDP6-GCC-DAS-HOST-V5-EQUIVALENCE-20261206-V223.json';require(sha(q)==p223['manifests'][q.name],'v5 evidence');v5=load(q)
    for k,h in v5['host_source_sha256'].items():
        n=Path(k).name;require(sha(old/n)==h,'old snapshot '+k);c=sha(new/n);require(sha(ROOT.parent/k)==c,'live snapshot drift '+k);hostsrc[k]=c
        if c!=h:
            require(k in source and source[k]==h,'unbound changed host source '+k)
            changed[k]=dict(previous_sha256=h,current_sha256=c,previous_snapshot=str(old/n));source[k]=c
    require(set(changed)=={'das/das.c','das/Makefile','das/DAS.SIXMD'},'V8 delta domain')
    pre={}
    for n,flags in (('das',[]),('das2',['-DDAS_PHASE2_PROGRAM'])):
        x,y=(subprocess.check_output(['cc','-DDAS_HOST',*flags,'-E','-P','das.c'],cwd=d) for d in (old,new));require(x==y==(w/(n+'-v8-preview-v229.i')).read_bytes()==(a.v223_work/(n+'-v5-preview-v223.i')).read_bytes(),'host preprocessing '+n);pre[n]=hashlib.sha256(x).hexdigest()
    binaries={}
    for n in ('das','das2','dxrcheck','dxrconvert','s6filter','s6text'):
        h=sha(new/n);require(h==sha(old/n)==v5['host_binary_sha256'][n],'host binary '+n);binaries[n]=h
        if n in prior['tools_sha256']:require(sha(a.prefix/'bin'/n)==h==prior['tools_sha256'][n],'selected tool '+n)
    require((new/'pdp10-dec-none-as').is_symlink() and (new/'pdp10-dec-none-as').resolve()==(new/'das').resolve(),'assembler alias');build=w/'build-host-v8-preview-v229.log';fast=w/'fast-host-v8-v229.log';require('suite das: 16 executed, 16 passed, 0 failed' in fast.read_text(),'fast suite result');require('cc -O2 -DDAS_HOST -o das das.c' in build.read_text() and 'cc -O2 -DDAS_HOST -DDAS_PHASE2_PROGRAM -o das2 das.c' in build.read_text(),'host build recipes')
    drift={}
    for k,h in source.items():
        c=sha(ROOT.parent/k)
        if c==h:continue
        require(k=='DAIMOS/userland/Makefile','unbound source '+k);ref=prior['retained_source_drift'][k]['commit'];blob=subprocess.check_output(['git','-C',str(ROOT.parent/'DAIMOS'),'show',ref+':userland/Makefile']);require(hashlib.sha256(blob).hexdigest()==h,'old DSH Makefile');drift[k]=dict(commit=ref,retained_sha256=h,current_sha256=c)
    for k,h in hostsrc.items():require(sha(ROOT.parent/k)==h,'publication source drift '+k)
    report=dict(schema='gcc-pdp6-host-v8-equivalence-v229',v5_evidence_sha256=sha(q),parent_sha256=sha(PARENT),script_sha256=sha(Path(__file__)),source_sha256=source,host_source_sha256=hostsrc,changed_sources=changed,retained_source_drift=drift,host_preprocessed_sha256=pre,host_binary_sha256=binaries,build_log_sha256=sha(build),fast_log_sha256=sha(fast),fast_passed=16,current_das_requalified=True,native_das_requalified=False,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 6 byte-identical host binaries, both complete preprocessed sources, 16 fast checks')


if __name__=='__main__':main()
