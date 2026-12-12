#!/usr/bin/env python3
"""Verify live archive readers/writer against the G3 framing/index oracles.

Test old and source-built candidates with identical inputs. Preserve
old failure outcomes and qualify the new tools independently. Rebuild
all shipped GCC archives from their exact member bytes, in original order.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/test-darc-framing-v162.py'))
I=runpy.run_path(str(ROOT/'tools/test-darc-index-v163.py'))
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
sha,require,write,read=(F[k] for k in ('sha','require','write','read'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output','candidate-link','candidate-darc'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';newlink=a.candidate_link.resolve();newdarc=a.candidate_darc.resolve()
    m=M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json';require(sha(m)=='49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5','installation anchor');inst=json.loads(m.read_text());tools={'dlink':newlink,'darc':newdarc};source=ROOT.parent/'DAIMOS/tools/host';src={n:sha(source/n) for n in ('dlink.c','dlink-strip-v1.inc','darc.c','dobj.c','dobj.h')};hashes={k:sha(v) for k,v in tools.items()}
    require(hashes=={'dlink':'cf8d6c3736b538ced3cf7a4199d0f53b33bf0c1b9986dba47c221455d91f28ea','darc':'8049fddabdba144e5612469f5d043dfd651eab6c4987b0bec02892973bd4d5ad'},'candidate binaries')
    def bind():
        for k,h in inst['tool_sha256'].items():require(sha(bin/k)==h,'live tool drift '+k)
        for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
        for k,h in src.items():require(sha(source/k)==h,'source drift '+k)
        for k,h in hashes.items():require(sha(tools[k])==h,'candidate drift '+k)
    bind()
    for name in tools:
        out=w/(name+'-rebuild');args=['cc','-O2','-std=c99','-Wall','-Wextra','-Werror','-o',out,source/(name+'.c'),source/'dobj.c'];subprocess.run(args,check=True,timeout=60);require(sha(out)==hashes[name],'source rebuild identity '+name)
    def invoke(cmd,log):
        with log.open('wb') as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=60)
        return r.returncode
    root,variants=F['variants']();jobs=[]
    for name,archive,accept,_ in variants:
        for b in (0,0o20):jobs.append(('framing',name,b,root,archive,F['T']['expected']('direct','archive',b,False) if accept else []))
    for r in I['fixtures']():jobs.append(('index',r['name'],r['base'],r['root'],r['provider'],r['expected']))
    require(len(jobs)==48,'archive reader test extent')
    def link(j):
        group,name,b,root,archive,want=j;d=w/group/(name+'-%o'%b);d.mkdir(parents=True);r=d/'root.dobj';arc=d/'lib.darc';write(r,root);write(arc,archive);row=dict(domain=group,name=name,base=b,expected_accepted=bool(want),root_sha256=sha(r),archive_sha256=sha(arc))
        for tag,exe in (('installed',bin/'dlink'),('candidate',newlink)):
            out=d/(tag+'.dxr');log=d/(tag+'.log');rc=invoke([exe,'-b','%o'%b,'-o',out,r,arc],log);ok=rc==0;correct=ok==bool(want) and out.exists()==ok and (not ok or read(out)==want);row[tag]=dict(returncode=rc,correct=correct,output_sha256=sha(out) if out.exists() else None,log_sha256=sha(log));require(tag!='candidate' or correct,'candidate archive reader '+name)
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(link,jobs))
    print('PASS 48 candidate framing/index links; installed incorrect',sum(not r['installed']['correct'] for r in rows),flush=True)
    writer=[];obj=F['object_words'];halt=F['HALT'];sym=F['symbol']
    for name,objects,accept in (('length-overflow',[obj(1,[halt]*(0o1000000-5),[],0,[],[])],False),('offset-overflow',[obj(1,[halt]*(0o1000000-8),[],0,[],[]),obj(1,[halt],[],0,[sym(1,1,'exported',0)],[])],False),('unindexed-tail',[obj(1,[halt]*(0o1000000-6),[],0,[],[]),obj(1,[halt],[],0,[],[])],True)):
        d=w/name;d.mkdir();inputs=[]
        for i,words in enumerate(objects):f=d/('%d.dobj'%i);write(f,words);inputs.append(f)
        row=dict(name=name,expected_accepted=accept,input_sha256=[sha(f) for f in inputs]);del objects
        for tag,exe in (('installed',bin/'darc'),('candidate',newdarc)):
            out=d/(tag+'.darc');log=d/(tag+'.log');rc=invoke([exe,'-o',out,*inputs],log);ok=rc==0;correct=ok==accept and out.exists()==ok;row[tag]=dict(returncode=rc,correct=correct,sha256=sha(out) if out.exists() else None,log_sha256=sha(log));require(tag!='candidate' or correct,'candidate writer '+name)
        if accept:require(row['installed']['sha256']==row['candidate']['sha256'],'valid tail archive changed')
        writer.append(row)
    print('PASS 3 candidate DARC writer extent cases; installed incorrect',sum(not r['installed']['correct'] for r in writer),flush=True)
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';archives=[]
    for path,h in sorted(inst['installed_sha256'].items()):
        if not path.startswith('lib/gcc-lib/pdp10-dec-none/3.2/') or not path.endswith('.a'):continue
        file=prefix/path;key=str(file.relative_to(lib));d=w/'archives'/key;d.mkdir(parents=True);words=O['words'](file);parsed=O['archive'](file);members=[]
        for i,offset in enumerate(sorted(parsed['members'])):
            n=words[offset];f=d/('%03d.dobj'%i);write(f,words[offset+1:offset+1+n]);members.append(f)
        out=d/'rebuilt.darc';require(invoke([newdarc,'-o',out,*members],d/'build.log')==0,'archive rebuild '+key);require(sha(out)==h,'archive byte delta '+key);archives.append(dict(archive=key,members=len(members),sha256=h))
    require(len(archives)==20 and sum(r['members'] for r in archives)==263,'archive domain');bind();result=dict(schema='gcc-pdp6-darc-live-v337',script_sha256=sha(Path(__file__)),source_sha256=src,candidate_sha256=hashes,installed_tool_sha256={k:sha(bin/k) for k in tools},reader=rows,writer=writer,archives=archives,reader_installed_failures=sum(not r['installed']['correct'] for r in rows),writer_installed_failures=sum(not r['installed']['correct'] for r in writer))
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 20 archives / 263 members exact',flush=True)

if __name__=='__main__':main()
