#!/usr/bin/env python3
"""Rebind historical integer printer cases after retirement of DIV alt0.

Every former register/memory positive DIV must fail recognition. The
surviving literal alternative moves from 2 to 1. All other cases and
all surviving per-case assembly must match the original exactly.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
sha,require=V['sha'],V['require']
ANCHORS={
 'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json':'c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd',
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
}
def load(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    old,system=[load(M/n,h) for n,h in ANCHORS.items()]
    dep=load(M/'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json','0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493')
    system['files']=dep['installed_files'];system['compiler_sha256']=dep['compiler_sha256']
    cc=p/V['LIB']
    def bind():
        require(sha(cc)==system['compiler_sha256'],'compiler')
        for k,h in system['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in system['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    base=Path(old['private_work']);hist=load(base/'strict-v309.json',old['reports']['strict-v309.json'])
    refs=[r for r in hist['rows'] if r['family']=='semantic-integer'];require(len(refs)==4,'profiles')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    def task(r):
        name=r['profile'];arch,bits=name.split('-');bits=int(bits);s=base/'strict-v309/semantic-integer'/name;d=w/name;d.mkdir()
        for f,k in [('gdb.log','log_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256')]:
            require(sha(s/f)==r[k],'old artifact '+f)
        original=(s/'probe.gdb').read_text()
        rows=V['cases'](bits);require(original==V['script'](arch,bits,rows),'original probe identity')
        t=original.replace("    if got!=code:raise RuntimeError('recognition '+str((k,code,got)))",
            """    if code==187 and a==0:
        if got!=-1:raise RuntimeError('retired DIV recognized '+str((k,got)))
        print('REJECT',k,code,a,got)
        continue
    if code==187:
        if a!=2:raise RuntimeError('unexpected original DIV alternative')
        a=1
    if got!=code:raise RuntimeError('recognition '+str((k,code,got)))""")
        require(t!=original,'probe remap')
        (d/'probe.gdb').write_text(t);(d/'seed.c').write_bytes((s/'seed.c').read_bytes())
        with (d/'gdb.log').open('wb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=300)
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'Python Exception' not in log and 'Traceback' not in log,'probe completion')
        require(sha(d/'seed.s')==sha(s/'seed.s'),'seed')
        before=[list(map(int,l.split()[1:])) for l in (s/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
        after=[l for l in log.splitlines() if l.startswith(('CASE ','REJECT '))]
        require(len(before)==len(after)==len(rows),'case extent')
        oldlines=(s/'printer.s').read_text().splitlines();newlines=(d/'printer.s').read_text().splitlines()
        i=j=0;reject=0;accepted=[]
        for k,(b,n,row) in enumerate(zip(before,after,rows)):
            ix,code,alt,length=b;require(ix==k and (code,alt)==row[:2],'original case')
            oldseq=oldlines[i:i+length];i+=length
            if (code,alt)==(187,0):
                require(n=='REJECT %d 187 0 -1'%k,'retired case '+n);reject+=1;continue
            nowalt=1 if code==187 else alt
            require(n=='CASE %d %d %d %d'%(k,code,nowalt,length),'case delta '+n)
            seq=newlines[j:j+length];j+=length;require(seq==oldseq,'printer sequence '+str(k))
            accepted.append(dict(index=k,code=code,alternative=nowalt,length=length,sequence_sha256=hashlib.sha256(('\n'.join(seq)+'\n').encode()).hexdigest()))
        require(i==len(oldlines) and j==len(newlines),'output extent')
        (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes())
        with (d/'as.log').open('wb') as f:subprocess.run([p/'bin/das','-c','-o',d/'probe.dobj',d/'wrapped.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
        print('PASS',name,len(accepted),reject,flush=True)
        return dict(profile=name,status='PASS',accepted=accepted,rejected=reject,original_script_sha256=sha(s/'probe.gdb'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log'),printer_sha256=sha(d/'printer.s'),object_sha256=sha(d/'probe.dobj'))
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(task,refs))
    bind()
    result=dict(schema='gcc-pdp6-integer-rebind-v541',parents=ANCHORS,compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=out,accepted=sum(len(r['accepted']) for r in out),rejected=sum(r['rejected'] for r in out),full_context_complete=False)
    require(result['accepted']==540 and result['rejected']==24,'extent')
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',result['accepted'],result['rejected'],flush=True)
if __name__=='__main__':main()
