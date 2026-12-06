#!/usr/bin/env python3
"""Check selected archive index semantics and replay resident veneer cases."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
T = runpy.run_path(str(ROOT/'tools/test-darc-framing-v162.py'))
U = T['T']
sha, require, run, read, write = (T[k] for k in ('sha','require','run','read','write'))
symbol, record, obj, make_archive = (T[k] for k in ('symbol','record','object_words','make_archive'))
HALT,CALL,RET,halves,sixbit = (T[k] for k in ('HALT','CALL','RET','halves','sixbit'))
PARENT = ROOT/'manifests/PDP6-GCC-DARC-FRAMING-REBASE-20261205-V162A.json'
HIST = ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REPLAY-20261205-V158.json'


def fixtures():
    root = obj(1,[HALT,CALL,CALL],[],0,
               [symbol(1,1,'start',0),symbol(2,0,'alpha',0),symbol(2,0,'gamma',0)],
               [record(1,1,2,0,2,0),record(1,2,2,0,3,0)],1)
    wrong = obj(1,[HALT],[],0,[symbol(1,1,'beta',0)],[])
    right = obj(1,[RET],[],0,[symbol(1,1,'alpha',0),symbol(1,1,'gamma',0)],[])
    first = obj(1,[HALT],[],0,[symbol(1,1,'alpha',0),symbol(1,1,'gamma',0)],[])
    undef = obj(1,[HALT],[],0,[symbol(2,0,'alpha',0)],[])
    for name,members,accepted,oldaccepted,body in (
        ('correct',[(right,['alpha','gamma'])],True,True,[RET]),
        ('duplicate-first',[(first,['alpha','gamma']),(right,['alpha','gamma'])],True,True,[HALT]),
        ('duplicate-reverse',[(right,['alpha','gamma']),(first,['alpha','gamma'])],True,True,[RET]),
        ('wrong-selected',[(wrong,['alpha']),(right,['gamma'])],False,True,[HALT,RET]),
        ('undefined-selected',[(undef,['alpha']),(right,['gamma'])],False,True,[HALT,RET]),
        ('unused-index',[(right,['alpha','gamma']),(wrong,['unused'])],True,True,[RET]),
    ):
        archive,_ = make_archive(members)
        for base in (0,0o20):
            address=base+2+len(body)
            image=[sixbit('DXR2  ')&~0o777777,(3+len(body))<<18,
                   halves(3+len(body),sixbit('TX2   ')>>18),
                   HALT,CALL|address,CALL|address,*body,0 if base else (1<<34)|(1<<33)]
            yield dict(name=name,base=base,relax=False,root=root,provider=archive,
                       has_provider=True,expected=image if accepted else [],
                       old_expected=image if oldaccepted else [])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','old-native','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir()
    tools=a.prefix.resolve()/'bin'
    parent=json.loads(PARENT.read_text())
    daimos=ROOT.parent/'DAIMOS'
    source=daimos/'userland/toolchain'
    require(sha(a.old_prefix/'bin/dlink')==parent['driver_selection']['dlink'],'parent binary')
    require(sha(a.old_native)==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],'parent source')
    cases=list(fixtures())
    for i,c in enumerate(cases):
        d=w/('host-%02d'%i);d.mkdir()
        write(d/'root.dobj',c['root']);write(d/'lib.darc',c['provider'])
        for tag,link,key in (('old',a.old_prefix/'bin/dlink','old_expected'),
                             ('new',tools/'dlink','expected')):
            out=d/(tag+'.dxr')
            ok=run([link,'-b','%o'%c['base'],'-o',out,d/'root.dobj',d/'lib.darc'],d/(tag+'.log'))
            want=c[key]
            require(ok==bool(want) and out.exists()==ok and (not ok or read(out)==want),
                    'index case '+str((i,c['name'],tag)))
            c[tag+'_sha256']=sha(out) if ok else None
    prior=json.loads(HIST.read_text())
    require(sha(HIST)==json.loads((ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REBASE-20261205-V158.json').read_text())['replays']['test-dlink-uuo-references-v158.py'],'historical identity')
    historic=[c for c in prior['cases'] if c['base'] or c['form'] in ('direct','address','mixed')]
    require(len(historic)==80,'historical domain')
    harness=ROOT/'misc/tools/dlink-darc-index-native-v163.c'
    include=[source,daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(tools.parent),PATH=str(tools)+':'+os.environ['PATH'])
    builds=[]
    groups=[('old-index',cases,True),('new-index',cases,False)]
    groups += [('new-uuo-%d'%i,historic[i:i+20],False) for i in range(0,80,20)]
    for name,cells,old in groups:
        d=w/name;d.mkdir()
        (d/'dlink.c').write_bytes((a.old_native if old else source/'dlink.c').read_bytes())
        header=d/'dlink-darc-index-fixture-v163.h'
        header.write_text(U['native_header'](cells),encoding='ascii')
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (source/'dobj.c',daimos/'userland/libc/stdlib.c',harness):
                asm=d/(mode+'-'+src.stem+'.s')
                cmd=[tools/'kcc','-Pgnu99','-S','-v=nostats','-x=pdp6','-m=gas']
                if mode=='noopt':cmd.append('-n')
                if old:cmd.append('-DEXPECT_OLD=1')
                cmd+=['-I'+str(path) for path in [d]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            log=d/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit','--exec-mode','step',
                 '--step-limit','30000000','--timeout','90','--workdir',d/mode,
                 '--name',name+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=110,env=env)
            builds.append(dict(group=name,mode=mode,cases=len(cells)*2,
                               assembly_sha256=[sha(x) for x in assemblies],
                               fixture_sha256=sha(header),log_sha256=sha(log),passed=True))
            print('PASS',name,mode,len(cells)*2,flush=True)
    report=dict(schema='darc-index-v163',parent_sha256=sha(PARENT),historical_sha256=sha(HIST),
                sources_sha256={str(f.relative_to(ROOT.parent)):sha(f) for f in
                     (source/'dlink.c',source/'dobj.c',source/'dobj.h',daimos/'tools/host/dlink.c',daimos/'tools/host/dobj.c')},
                old_native_sha256=sha(a.old_native),tool_sha256=sha(Path(__file__)),
                harness_sha256=sha(harness),
                tools_sha256={k:sha(tools/k) for k in ('dlink','darc','das','kcc','p10run','pdp6')},
                cases=cases,builds=builds,source_complete=False,deployment_ready=False)
    (w/'results-v163.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print('12 host, 48 new native index, 320 historical native reference cases PASS')


if __name__=='__main__':
    main()
