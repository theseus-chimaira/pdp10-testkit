#!/usr/bin/env python3
"""Rebuild the remaining G4 direct and compatibility callers on installed tools.

Retain model results only for an identical reconstructed complete image/map,
identical emulator binaries, and verified historical log hashes and markers.
Changed images execute on both installed models. Assembly caller coverage is
not a C-lowering claim; header dependencies are audited separately.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
C = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
R = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v169.py'))
I = C['T']
F = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-float-v168.py'))
O, L, require = C['O'], C['L'], C['require']
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
DOMAINS = (
 ('integer','INTEGER-REPLAY-20261205-V167','gcc-task-g4-integer-v167.gE1LCmQ8/check-r2-v167',190,'9af6e85f5561218211df7dc2eec358a0deef7c330eb2800121544de9ca405809'),
 ('floating','FLOAT-REPLAY-20261205-V168','gcc-task-g4-float-v168.Zz2Zchke/check-v168',112,'faa9e5f96beb3ac37c6661003e957465a86fa2d9b9e5a0b6e953304fdbc77ae3'),
 ('compat','COMPAT-20261205-V169','gcc-task-g4-compat-v169.vwf6PNtf/check-v169',88,'ebac747a0fb9e8622c2e5909fc54c4ef27b6f83eabcc14390d9a89292c78a980'),
 ('remaining','REMAINING-REPLAY-20261205-V169','gcc-task-g4-remaining-v169.ycwbjYJp/check-v169',80,'e70bb1bfb6d4a85831e3edf721105e96babc4d11c66369d23a7a293bc811213f'),
)
INSTALL = 'PDP6-GCC-INSTALLED-20261208-V325.json'
INSTALL_SHA = 'e65a8ffaffe64936bc9a132e40ecb050bcdd52d384d4d80d94c877f8a07696df'
PARENTS = (
 ('PDP6-GCC-RUNTIME-EXECUTION-RETURN-20261208-V310.json','b1338a053eed94f756fb000e74f896ef9fa0846e965a216bfd684259742fa78e','runtime-r3-v310.json','runtime-r3-v310'),
 ('PDP6-GCC-RUNTIME-CONTEXT-20261208-V311.json','36fd05e55b9c6561ece1f004ab3b4d07cc8e8734d07369f0ccdd718da6b52c4c','context-r3-v311.json','context-r3-v311'),
)


def verify_logs(d, addr, names, expected, hashes):
    a, s = (d/n for n in names)
    require([sha(a),sha(s)] == hashes, 'historical log hash')
    al, sl = a.read_text().splitlines(), s.read_text()
    require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0])) and
            'HALT instruction, PC: 000000' in sl, 'model halt')
    for i,(name,value) in enumerate(zip(('__test_exit','fail_id'),expected)):
        require(al[i+1]=='P10RUN_WORD_V1 %d %06o %012o'%(i,addr[name],value) and
                re.search(r'^CHECK '+name+r'\s*\n0*%o:\s+%012o\s*$'%(addr[name],value),sl,re.M),
                'historical result marker')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir()
    bin,lib=prefix/'bin',prefix/LIB
    require(sha(M/INSTALL)==INSTALL_SHA,'installation manifest')
    install=json.loads((M/INSTALL).read_text())
    for k,h in install['files'].items():require(sha(prefix/k)==h,'installed file '+k)
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    tools={k:sha(bin/k) for k in ('das','dlink','pdp10-dec-none-gcc','pdp6','pdp6-aap-batch-v1','dxrconvert')}
    parent_rows={};parent_hashes={}
    for n,h,report,sub in PARENTS:
        require(sha(M/n)==h,'parent '+n);p=json.loads((M/n).read_text());d=Path(p['private_work']);f=d/report
        require(sha(f)==p['reports'][report],'parent report '+report)
        parent_hashes[n]=h
        for r in json.loads(f.read_text())['rows']:
            parent_rows[r['group'],r['cell']]=(r,d/sub/r['group']/r['cell'])
    jobs=[];archives={};historical_models={};manifests={};crts={}
    for group,n,folder,count,h in DOMAINS:
        m=M/('PDP6-GCC-RUNTIME-'+n+'.json');require(sha(m)==h,'historical manifest '+group)
        hist=json.loads(m.read_text());manifests[m.name]=h
        require(len(hist['rows'])==count,'historical count '+group)
        folder=Path.home()/'tmp'/folder
        require(sha(folder/'crt.dobj')==hist['crt_sha256'],'historical CRT '+group)
        crt=w/(group+'-crt.dobj');L['run']([bin/'das','-F','-C','-O',crt,C['CRT']],w/(group+'-crt.log'),env)
        crts[group]=sha(crt)
        historical_models[group]=all(tools[k]==hist['tools_sha256'][k] for k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'))
        for r in hist['rows']:
            b,arch,key=r['bits'],r['arch'],r['archive'];raw='raw72/' if b==72 else '';libc=raw+'freestanding/libp10c-v2.a'
            keys=(key,) if group=='remaining' else (libc,key)
            if group=='floating':
                provider,keys=F['providers'](b,arch,r['symbol']);require(provider==key,'floating provider')
            for k in keys:archives[k]=sha(lib/k)
            jobs.append((group,folder,crt,r,keys,hist))
    arcs={k:O['archive'](lib/k) for k in archives}
    vectors={b:I['cases'](b) for b in (71,72)}
    assembly=I['V']['assembly']

    def task(job):
        group,folder,crt,r,keys,hist=job
        b,arch,key=r['bits'],r['arch'],r['archive'];direct=group in ('integer','floating')
        cell=('%d-%s-%s-%04d'%(b,arch,r['symbol'],r['batch']) if direct else '%d-%s-%s'%(b,arch,r['tag']))
        old=folder/cell;d=w/group/cell;d.mkdir(parents=True)
        result=dict(group=group,cell=cell,status='FAIL')
        try:
            terminal=r.get('terminal',False)
            names=[r['symbol']] if direct else r.get('names',[x['symbol'] for x in r.get('entries',[])])
            pr,prior=parent_rows[group,cell]
            source=old/'oracle.s'
            if group=='compat' and (old/'oracle.c').exists():source=old/'oracle.c'
            require(sha(source)==r['input_sha256'],'historical source')
            require(sha(old/'oracle.dobj')==r['object_sha256'],'historical object')
            if group=='remaining' and (old/'oracle.c').exists():
                source=old/'oracle.c'
                require(source.read_text()==C['HELPER'].read_text()+'\nvolatile unsigned fail_id;\n','historical C fixture')
                rel=str(C['HELPER'].relative_to(ROOT.parent))
                require(sha(C['HELPER'])==hist['source_sha256'][rel],'historical helper')
            text=source.read_text()
            if direct and pr['status']=='FRESH_PASS':
                require(group=='integer' and b==71,'corrected oracle domain')
                oldv=vectors[b][r['symbol']][r['batch']:r['batch']+128]
                require(len(oldv)==r['vectors'] and assembly(r['symbol'],oldv)==text,'old integer oracle')
                newv=[(args,(ret[0],ret[1]|(ret[0]&(1<<35))) if r['symbol'] in ('__udivdi3','__umoddi3') else ret) for args,ret in oldv]
                text=assembly(r['symbol'],newv)
                require(sha(prior/'oracle.s')==pr['source_sha256'] and text==(prior/'oracle.s').read_text(),'corrected independent oracle')
            f=d/source.name;f.write_text(text,encoding='ascii');obj=d/'oracle.dobj'
            if f.suffix=='.c':
                flags=['-march='+arch,'-mlong-long-%dbit'%b,'-O2','-fno-builtin']
                if group=='remaining':
                    asm=d/'oracle.s';L['run']([bin/'pdp10-dec-none-gcc',*flags,'-fno-common','-S',f,'-o',asm],d/'compile.log',env)
                    L['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env)
                else:L['run']([bin/'pdp10-dec-none-gcc',*flags,'-std=c99','-ffreestanding','-c',f,'-o',obj],d/'compile.log',env)
            else:L['run']([bin/'das','-F','-C','-O',obj,f],d/'assemble.log',env)
            roots=[crt,obj];L['run']([bin/'dlink','--integer-abi=%d'%b,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in keys]],d/'link.log',env)
            addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,names,terminal)
            for n in names:require([key,arcs[key]['index'][n]] in link['selected'],'incorrect provider '+n)
            expected=(1,1 if group=='remaining' else 0) if terminal else (0,0)
            retain=historical_models[group] and all(link[k]==pr[k] for k in ('image_sha256','map_sha256'))
            if retain:
                fresh=pr['status']=='FRESH_PASS';where=prior if fresh else old
                if direct:
                    lognames=('aap.log','simh.log') if fresh else ('aap-v103.log','simh-v103.log')
                    hashes=[pr[k] for k in (('aap_log_sha256','simh_log_sha256') if fresh else ('old_aap_log_sha256','old_simh_log_sha256'))]
                elif group=='compat':
                    lognames=('aap.log','simh.log');hashes=[(pr if fresh else r)[k] for k in ('aap_log_sha256','simh_log_sha256')]
                else:
                    ver='v169' if terminal else 'v103';lognames=('aap-'+ver+'.log','simh-'+ver+'.log')
                    hashes=[(pr if fresh else r)[k] for k in (('aap_log_sha256','simh_log_sha256') if fresh else ('aap_sha256','simh_sha256'))]
                require(sha(where/'guest.dxr')==link['image_sha256'] and sha(where/'guest.map')==link['map_sha256'],'prior image/map bytes')
                verify_logs(where,addr,lognames,expected,hashes)
                result.update(status='RETAINED_IDENTITY',model_log_paths=[str(where/n) for n in lognames],model_log_sha256=hashes)
            else:
                if group=='remaining' and terminal:
                    R['execute_terminal'](bin,d,d/'guest.dxr',addr,env);lognames=('aap-v169.log','simh-v169.log')
                else:
                    C['execute'](bin,d,d/'guest.dxr',addr,env,terminal);lognames=('aap.log','simh.log')
                hashes=[sha(d/n) for n in lognames];verify_logs(d,addr,lognames,expected,hashes)
                result.update(status='FRESH_PASS',model_log_paths=[str(d/n) for n in lognames],model_log_sha256=hashes)
            result.update(source_sha256=sha(f),object_sha256=sha(obj),historical_object_identical=sha(obj)==r['object_sha256'],archive=key,providers=list(keys),names=names,terminal=terminal,**link)
        except Exception as e:result.update(status='FAIL',error=str(e))
        print(group,cell,result['status'],result.get('error',''),flush=True)
        return result
    rows=[]
    with (w/'progress-v331.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for r in pool.map(task,jobs):rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    require(len(rows)==470 and len({(r['group'],r['cell']) for r in rows})==470,'coverage extent')
    for k,h in archives.items():require(sha(lib/k)==h,'archive changed '+k)
    for k,h in tools.items():require(sha(bin/k)==h,'tool changed '+k)
    counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-runtime-remaining-v331',installation_sha256=INSTALL_SHA,script_sha256=sha(__file__),historical_manifests=manifests,parent_manifests=parent_hashes,tool_sha256=tools,archive_sha256=archives,crt_sha256=crts,rows=rows,counts=dict(counts),fresh_model_runs=2*counts['FRESH_PASS'],retained_model_runs=2*counts['RETAINED_IDENTITY'],full_g4_complete=False)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    require(not counts['FAIL'],'runtime rebind')

if __name__=='__main__':main()
