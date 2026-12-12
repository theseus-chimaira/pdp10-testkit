#!/usr/bin/env python3
"""Install the source-qualified DLINK and DARC pair transactionally.

Only replace the two canonical executable files. Verify driver aliases,
positive and negative live smoke tests, and all unchanged installed inputs.
On any failure restore the exact original executables.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import stat
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
sha,require,load=B['sha'],B['require'],B['read_json']
PRIOR=Path.home()/'tmp/gcc-phase-g-reloc-v337.hFO4akFN'
G3='b33bd5e8548e7e65e959118be7e7aacbd2a80f5e251a859b3ab0a8bc67dad41b'
DARC='912d0fc82846b9a8e3a5bc00ec737468e8f61f69fb67b4407fac885062cba3db'


def replace(src,dest,mode):
    fd,name=tempfile.mkstemp(prefix='.host-link-v338.',dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as out,src.open('rb') as inp:
            shutil.copyfileobj(inp,out);out.flush();os.fsync(out.fileno())
        os.chmod(name,mode);os.replace(name,dest)
    finally:
        if os.path.exists(name):os.unlink(name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';backup=w/'backup';backup.mkdir()
    require(sha(B['MANIFEST'])==B['MANIFEST_SHA'],'v334 manifest');m=load(B['MANIFEST']);before=dict(m['tool_sha256'])
    require(sha(PRIOR/'g3-candidate.json')==G3 and sha(PRIOR/'darc-check-r3.json')==DARC,'candidate reports');g=load(PRIOR/'g3-candidate.json');d=load(PRIOR/'darc-check-r3.json')
    require(len(g['fixture_objects'])==201 and len(g['links'])==378 and sum(not r['accepted'] for r in g['links'])==72 and len(g['gcc'])==72 and all(r['status']=='PASS' for r in g['gcc']),'relocation evidence')
    require(len(d['reader'])==48 and len(d['writer'])==3 and all(r['candidate']['correct'] for r in d['reader']+d['writer']),'archive cases')
    require(len(d['archives'])==20 and sum(r['members'] for r in d['archives'])==263,'archive domain')
    require(d['installed_tool_sha256']=={k:before[k] for k in ('dlink','darc')},'old executable identity')
    source=ROOT.parent/'DAIMOS/tools/host'
    for k,h in d['source_sha256'].items():require(sha(source/k)==h,'source drift '+k)
    for k,h in m['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in before.items():require(sha(bin/k)==h,'old tool drift '+k)
    candidates={k:PRIOR/(k+'-current-source-v337') for k in ('dlink','darc')};after=dict(before,**d['candidate_sha256']);require(g['linker_sha256']==after['dlink'],'qualified linker')
    modes={}
    for k,f in candidates.items():
        dest=bin/k;require(dest.is_file() and not dest.is_symlink() and dest.stat().st_nlink==1,'unsafe destination '+k);require(sha(f)==after[k],'candidate '+k);shutil.copy2(dest,backup/k);require(sha(backup/k)==before[k],'backup '+k);modes[k]=stat.S_IMODE(dest.stat().st_mode)
    alias=bin/'pdp10-dec-none-darc';driver_link=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/dlink';require(alias.is_symlink() and alias.resolve()==bin/'darc' and driver_link.is_symlink() and driver_link.resolve()==bin/'dlink','canonical aliases')
    journal=dict(prefix=str(prefix),backup=str(backup),before={k:before[k] for k in candidates},after={k:after[k] for k in candidates},state='PREPARED');B['atomic_json'](w/'transaction.json',journal)
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    def run(cmd,log,accept=True):
        with log.open('wb') as f:r=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        require((r.returncode==0)==accept,'smoke status '+str(log));return sha(log)
    done=[];smokes=[];profiles=[]
    try:
        for k,f in candidates.items():require(sha(bin/k)==before[k],'concurrent drift '+k);replace(f,bin/k,modes[k]);done.append(k)
        for k,h in after.items():require(sha(bin/k)==h,'installed tool '+k)
        for k,h in m['installed_sha256'].items():require(sha(prefix/k)==h,'unchanged installed file '+k)
        for arch in ('base','pdp6','166'):
            for bits in (71,72):
                gcc=bin/'pdp10-dec-none-gcc';flags=['-march='+arch,'-mlong-long-%dbit'%bits];selected=Path(subprocess.check_output([gcc,*flags,'-print-prog-name=dlink'],env=env,text=True).strip()).resolve();require(selected==bin/'dlink' and sha(selected)==after['dlink'],'driver linker selection');profiles.append(dict(arch=arch,bits=bits,linker=str(selected),sha256=sha(selected)))
        require(sha(alias)==after['darc'],'archive alias')
        old=PRIOR/'g3-candidate/fixtures';root=old/'0-text-lh-local-text.dobj';bad=w/'relative-lh.dxr';log=w/'relative-lh.log';h=run([bin/'dlink','-b','00','-o',bad,root],log,False);require(not bad.exists() and 'LH18 relocation needs fixed-base DXR linking' in log.read_text(),'LH18 negative');smokes.append(dict(test='relative LH18',log_sha256=h,expected_reject=True))
        good=w/'fixed-lh.dxr';h=run([bin/'dlink','-b','01000','-o',good,root],w/'fixed-lh.log');require(sha(good)==sha(old/'0-text-lh-local-text-1000.dxr'),'fixed LH18 identity');smokes.append(dict(test='fixed LH18',image_sha256=sha(good),log_sha256=h))
        old=PRIOR/'darc-check-r3';bad=w/'wrong-index.dxr';folder=old/'index/wrong-selected-0';h=run([bin/'dlink','-b','0','-o',bad,folder/'root.dobj',folder/'lib.darc'],w/'wrong-index.log',False);require(not bad.exists(),'selected index negative output');smokes.append(dict(test='wrong selected index',log_sha256=h,expected_reject=True))
        folder=old/'framing/zero-member-count-0';bad=w/'zero-count.dxr';h=run([bin/'dlink','-b','0','-o',bad,folder/'root.dobj',folder/'lib.darc'],w/'zero-count.log',False);require(not bad.exists(),'framing negative output');smokes.append(dict(test='zero member count',log_sha256=h,expected_reject=True))
        bad=w/'oversize.darc';h=run([alias,'-o',bad,old/'length-overflow/0.dobj'],w/'oversize.log',False);require(not bad.exists(),'oversize archive output');smokes.append(dict(test='archive length overflow',log_sha256=h,expected_reject=True))
        # The actual selected compiler driver must link and execute one
        # bounded integration fixture in each ABI/architecture profile.
        smoke=w/'memory-smoke.log'
        with smoke.open('wb') as log:subprocess.run(['python3',str(ROOT/'tools/test-pdp6-libc-memory-v58.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
        require('FAIL' not in smoke.read_text(),'integration smoke failure')
        for k,h in after.items():require(sha(bin/k)==h,'post-smoke tool drift '+k)
        for k,h in m['installed_sha256'].items():require(sha(prefix/k)==h,'post-smoke input drift '+k)
        report=dict(schema='gcc-pdp6-host-link-install-v338',script_sha256=sha(__file__),candidate_g3_sha256=G3,candidate_darc_sha256=DARC,backup=str(backup),source_sha256=d['source_sha256'],before_tool_sha256=before,tool_sha256=after,installed_sha256=m['installed_sha256'],driver_profiles=profiles,smokes=smokes,memory_smoke_log_sha256=sha(smoke),state='INSTALLED',rollback=False)
        with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
        journal['state']='INSTALLED';B['atomic_json'](w/'transaction.json',journal)
    except BaseException:
        for k in reversed(done):replace(backup/k,bin/k,modes[k]);require(sha(bin/k)==before[k],'rollback '+k)
        journal['state']='ROLLED_BACK';B['atomic_json'](w/'transaction.json',journal);raise
    print('PASS installed DLINK/DARC; aliases, six driver selections, five smoke controls and integration smoke',flush=True)

if __name__=='__main__':main()
