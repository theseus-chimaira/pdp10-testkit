#!/usr/bin/env python3
"""Install the v332 qualified common libc, with exact backup and rollback.

Only three archive files and ten corresponding native assembly listings
are replaced. Preserve both ABI identities and the separate OS libc.
Rebuild/link/execute the installed-view smoke tests before accepting.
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
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
O,C,L,sha,require=(R[k] for k in ('O','C','L','sha','require'))
PARENT='PDP6-GCC-PHASE-G-BUILD-20261208-V332.json'
PARENT_SHA='b5a22ca2654e30b120f2d209672e84f1a4de78f4c1a309bd7bf1347e7723ce9d'
MEMORY=('kcc-libc-memcpy-v1','kcc-libc-memmove-v1','kcc-libc-memset-v1','kcc-libc-memcmp-v2','p10bytes-v2')


def atomic_copy(src,dest,mode):
    fd,tmp=tempfile.mkstemp(prefix='.libc-install-v333.',dir=dest.parent)
    try:
        with os.fdopen(fd,'wb') as out,src.open('rb') as inp:
            shutil.copyfileobj(inp,out);out.flush();os.fsync(out.fileno())
        os.chmod(tmp,mode);os.replace(tmp,dest)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();backup=w/'backup';backup.mkdir()
    require(sha(M/PARENT)==PARENT_SHA,'v332 manifest');parent=json.loads((M/PARENT).read_text());src=Path(parent['work'])/'optional'
    require(sha(Path(parent['work'])/'optional.json')==parent['reports']['optional.json'],'optional report identity')
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'compiler install manifest');ins=json.loads((M/R['INSTALL']).read_text())
    before=dict(ins['files']);before.update({str(R['LIB']/k):h for k,h in parent['installed_archive_sha256'].items()});before['lib/libc.a']=sha(prefix/'lib/libc.a')
    native='freestanding/libp10c-v2.a';raw='raw72/'+native
    candidates={r['archive']:r for r in parent['optional_archives'] if r['archive'] in (native,raw)}
    require(len(candidates)==2 and parent['core']['counts']=={'FRESH_PASS':52,'IDENTITY_PASS':22},'candidate evidence')
    changes={};paths={}
    for rel,key in ((R['LIB']/native,native),(R['LIB']/raw,raw),(Path('lib/kcc')/native,native)):
        row=candidates[key];f=Path(row['current_path']);require(sha(f)==row['current_sha256'],'candidate archive');before[str(rel)]=row['installed_sha256'];paths[str(rel)]=f
    for folder in (R['LIB']/'freestanding',Path('lib/kcc/freestanding')):
        for name in MEMORY:
            rel=str(folder/(name+'.s'));old=src/'old-core'/(name+'.s');new=src/'native'/(name+'.s');before[rel]=sha(old)
            # Bind the listing to the canonical current source as well.
            require(sha(new)==sha(ROOT.parent/'kcc/runtime/libc'/new.name),'current assembly source drift '+name)
            paths[rel]=new
    require(len(paths)==13,'install scope')
    for rel,h in before.items():require(sha(prefix/rel)==h,'before identity '+rel)
    for rel,f in paths.items():
        dest=prefix/rel;require(dest.is_file() and not dest.is_symlink(),'unsafe destination '+rel)
        save=backup/rel;save.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dest,save);require(sha(save)==before[rel],'backup identity')
        changes[rel]=dict(before=before[rel],after=sha(f),mode=stat.S_IMODE(dest.stat().st_mode))
    after=dict(before);after.update({k:v['after'] for k,v in changes.items()})
    journal=w/'transaction.json';journal.write_text(json.dumps(dict(prefix=str(prefix),changes=changes,backup=str(backup)),indent=2,sort_keys=True)+'\n')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','SIMH_PDP6'):env.pop(k,None)
    toolnames=('pdp10-dec-none-gcc','kcc','das','dlink','darc','pdp6','pdp6-aap-batch-v1','dxrconvert','p10run')
    tools={k:sha(prefix/'bin'/k) for k in toolnames};done=[]
    try:
        for rel,f in paths.items():
            require(sha(prefix/rel)==before[rel],'concurrent destination drift '+rel)
            atomic_copy(f,prefix/rel,changes[rel]['mode']);done.append(rel)
        for rel,h in after.items():require(sha(prefix/rel)==h,'installed identity '+rel)
        # The existing integration test exercises p10run's compiler-specific
        # runtime selection, not just explicit archive arguments to DLINK.
        log=w/'smoke.log'
        with log.open('wb') as out:
            subprocess.run(['python3',str(ROOT/'tools/test-pdp6-libc-memory-v58.py')],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=240)
        lines=log.read_text().splitlines();require(lines[-1]=='12/12 compiled C memory configurations PASS','smoke summary')
        evidence=Path(next(x.split(': ',1)[1] for x in lines if x.startswith('Evidence: ')))
        rows=[]
        for d in sorted(evidence.iterdir()):
            if not (d/'caller-v58.s').is_file():continue
            row={'cell':d.name,'assembly_sha256':sha(d/'caller-v58.s'),'models':{}}
            for model in ('aap','simh'):
                folder=d/model;report=folder/'guest.report.txt';fields=dict(x.split('=',1) for x in report.read_text().splitlines() if '=' in x)
                require(fields['result']=='PASS','guest result');libc=Path(fields['libc']).resolve();require(libc.is_relative_to(prefix),'libc path')
                require(str(libc.relative_to(prefix)) in paths,'unexpected libc path');require(sha(libc)==after[str(libc.relative_to(prefix))],'selected libc identity')
                row['models'][model]=dict(report_sha256=sha(report),image_sha256=sha(folder/'guest.dxr'),libc=str(libc),integer_abi=fields['integer_abi'])
            require(row['models']['aap']['image_sha256']==row['models']['simh']['image_sha256'],'model image mismatch');rows.append(row)
        require(len(rows)==6,'smoke cell extent')
        for rel,h in after.items():require(sha(prefix/rel)==h,'post-smoke drift '+rel)
        for k,h in tools.items():require(sha(prefix/'bin'/k)==h,'tool changed '+k)
        report=dict(schema='gcc-pdp6-core-install-v333',parent_sha256=PARENT_SHA,script_sha256=sha(__file__),prefix=str(prefix),backup=str(backup),files=changes,installed_sha256=after,tool_sha256=tools,smoke_evidence=str(evidence),smoke_log_sha256=sha(log),smoke_script_sha256=sha(ROOT/'tools/test-pdp6-libc-memory-v58.py'),rows=rows,model_runs=12,rollback=False)
        with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    except BaseException:
        for rel in reversed(done):atomic_copy(backup/rel,prefix/rel,changes[rel]['mode'])
        for rel in done:require(sha(prefix/rel)==before[rel],'rollback identity '+rel)
        (w/'rollback-v333.txt').write_text('Restored %d files.\n'%len(done));raise
    print('13 files installed, 12 live smoke executions PASS; backup:',backup,flush=True)

if __name__=='__main__':main()
