#!/usr/bin/env python3
"""Validate DARC member framing, selected boundaries and writer limits."""
import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-DXR-LIMITS-REBASE-20261205-V160A.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,object_words,read,sha,require,run=(
    H[k] for k in ('sixbit','halves','symbol','record','object_words','read','sha','require','run'))
write=H['H']['write']
HALT=H['HALT']
CALL=halves(0o260<<9|0o17<<5,0)
UUO=halves(0o40<<9|1,0)
RET=0o263740000000
NAME='dsys_exit'

T=runpy.run_path(str(ROOT/'tools/test-dlink-uuo-references-v158.py'))

def make_archive(objects):
    index=[]
    for obj,names in objects:
        for name in names:
            index.append((name,H['H']['name_words'](name)))
    off=2+sum(1+len(words) for name,words in index)
    offsets=[]
    words=[sixbit('DARC1 '),halves(len(objects),len(index))]
    for obj,names in objects:
        offsets.append(off)
        for name in names:
            words+=[halves(off,len(name)),*H['H']['name_words'](name)]
        off+=1+len(obj)
    for obj,names in objects:
        words+=[len(obj),*obj]
    return words,offsets


def variants():
    root,one=T['fixtures']('direct','archive')
    off=one[2]>>18
    member=one[off+1:]
    spare=object_words(1,[HALT],[],0,[],[])
    two,offs=make_archive([(spare,[]),(member,[NAME])])
    reversed_two,rev=make_archive([(member,[NAME]),(spare,[])])
    def at(words,i,value):
        out=words[:];out[i]=value;return out
    # Some malformed archives have internally consistent outer framing
    # but the selected object's parsed length does not match that framing.
    return root,[
        ('valid',one,True,True),
        ('valid-second',two,True,True),
        ('valid-first',reversed_two,True,True),
        ('zero-member-count',at(one,1,1),False,True),
        ('excess-member-count',at(one,1,halves(2,1)),False,True),
        ('zero-length',at(one,off,0),False,True),
        ('small-length',at(one,off,4),False,True),
        ('reserved-length-half',at(one,off,halves(1,len(member))),False,True),
        ('long-length',at(one,off,len(member)+1),False,True),
        ('padded-member',at(one,off,len(member)+1)+[0],False,True),
        ('truncated-member',one[:-1],False,False),
        ('trailing-word',one+[0],False,True),
        ('index-zero',at(one,2,halves(0,len(NAME))),False,False),
        ('index-in-payload',at(one,2,halves(off+1,len(NAME))),False,False),
        ('index-past-end',at(one,2,halves(len(one),len(NAME))),False,False),
        ('unselected-zero-length',at(two,offs[0],0),False,True),
        ('unselected-count-short',at(reversed_two,1,halves(1,1)),False,True),
        ('unselected-truncated',reversed_two[:-1],False,True),
    ]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','old-source-dir','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    tools=a.prefix.resolve()/'bin';old=a.old_prefix.resolve()/'bin'
    parent=json.loads(PARENT.read_text())
    require(sha(old/'dlink')==parent['driver_selection']['dlink'],'old host identity')
    daimos=ROOT.parent/'DAIMOS'
    source=daimos/'userland/toolchain'
    for name in ('dobj.c','dobj.h','dlink.c','darc.c'):
        require(sha(a.old_source_dir/('native-before-v162-'+name))==
                parent['source_sha256']['DAIMOS/userland/toolchain/'+name]
                if 'DAIMOS/userland/toolchain/'+name in parent['source_sha256'] else True,
                'old source identity '+name)
    root,variants_=variants()
    cases=[]
    for name,lib,valid,old_valid in variants_:
        for base in (0,0o20):
            d=w/(name+'-%o'%base);d.mkdir()
            rootfile=d/'root.dobj';archive=d/'lib.darc'
            write(rootfile,root);write(archive,lib)
            want=T['expected']('direct','archive',base,False)
            row=dict(name=name,base=base,root=root,provider=lib,has_provider=True,
                     relax=False,expected=want if valid else [],
                     old_expected=want if old_valid else [])
            for tag,link,accept in (('old',old/'dlink',old_valid),('new',tools/'dlink',valid)):
                out=d/(tag+'.dxr')
                ok=run([link,'-b','%o'%base,'-o',out,rootfile,archive],d/(tag+'.log'))
                require(ok==accept and out.exists()==ok and (not ok or read(out)==want),
                        'framing decision '+str((name,base,tag,ok,accept)))
                row[tag+'_sha256']=sha(out) if ok else None
            cases.append(row)
    # A full-size object is valid DOBJ1 but its archive length cannot be
    # encoded in RH18. A second member can also exceed the index offset.
    writer=[]
    for name,objects in (
            ('length-overflow',[object_words(1,[HALT]*(0o1000000-5),[],0,[],[])]),
            ('offset-overflow',[object_words(1,[HALT]*(0o1000000-8),[],0,[],[]),
               object_words(1,[HALT],[],0,[symbol(1,1,'exported',0)],[])]),
            ('unindexed-tail',[object_words(1,[HALT]*(0o1000000-6),[],0,[],[]),
               object_words(1,[HALT],[],0,[],[])])):
        d=w/name;d.mkdir()
        inputs=[]
        for i,obj in enumerate(objects):
            f=d/('%d.dobj'%i);write(f,obj);inputs.append(f)
        row=dict(name=name,inputs=[sha(f) for f in inputs])
        for tag,darc,accept in (('old',old/'darc',True),
                                ('new',tools/'darc',name=='unindexed-tail')):
            out=d/(tag+'.darc')
            ok=run([darc,'-o',out,*inputs],d/(tag+'.log'))
            require(ok==accept and out.exists()==ok,'writer extent '+name+' '+tag)
            row[tag]=dict(accepted=ok,sha256=sha(out) if ok else None)
        if name=='unindexed-tail':
            require(row['old']==row['new'],'unindexed tail compatibility')
        writer.append(row)
    # The full fixed-base matrix exercises real native DLINK, not a
    # host port. Use a short old matrix to reproduce both v161 failures.
    resident=[c for c in cases if c['base']==0o20]
    old_resident=[c for c in resident if c['name'] in
                  ('valid','zero-member-count','zero-length')]
    harness=ROOT/'misc/tools/dlink-darc-framing-native-v162.c'
    include=[source,daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in
                ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(tools.parent),PATH=str(tools)+':'+os.environ['PATH'])
    builds=[]
    for tag in ('old','new'):
        d=w/('resident-'+tag);d.mkdir()
        for name in ('dlink.c','dobj.c','dobj.h'):
            f=a.old_source_dir/('native-before-v162-'+name) if tag=='old' else source/name
            (d/name).write_bytes(f.read_bytes())
        cells=old_resident if tag=='old' else resident
        header=d/'dlink-darc-framing-fixture-v162.h'
        header.write_text(T['native_header'](cells),encoding='ascii')
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (d/'dobj.c',daimos/'userland/libc/stdlib.c',harness):
                asm=d/(mode+'-'+src.stem+'.s')
                cmd=[tools/'kcc','-Pgnu99','-S','-v=nostats','-x=pdp6','-m=gas']
                if mode=='noopt':cmd.append('-n')
                if tag=='old':cmd.append('-DEXPECT_OLD=1')
                cmd+=['-I'+str(path) for path in [d]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),
                        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            log=d/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit','--exec-mode','step',
                 '--step-limit','30000000','--timeout','90','--workdir',d/mode,
                 '--name',tag+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,
                               check=True,timeout=110,env=env)
            builds.append(dict(version=tag,mode=mode,cases=len(cells)*2,
                               assembly_sha256=[sha(x) for x in assemblies],
                               fixture_sha256=sha(header),log_sha256=sha(log),passed=True))
            print('PASS native archive framing',tag,mode,flush=True)
    report=dict(schema='darc-framing-v162',parent_sha256=sha(PARENT),
                tool_sha256=sha(Path(__file__)),harness_sha256=sha(harness),
                source_sha256={str(f.relative_to(ROOT.parent)):sha(f) for f in
                    [*(source/n for n in ('dobj.c','dobj.h','dlink.c','darc.c')),
                     daimos/'tools/host/dobj.c',daimos/'tools/host/dobj.h']},
                tools_sha256={k:sha(tools/k) for k in ('dlink','darc','das','kcc','p10run','pdp6')},
                cases=cases,writer=writer,builds=builds,
                source_complete=False,deployment_ready=False)
    (w/'results-v162.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(len(cases),'host cases;',
          sum(bool(c['expected'])!=bool(c['old_expected']) for c in cases),
          'old incorrect acceptances;',sum(x['cases'] for x in builds if x['version']=='new'),
          'native candidate cases; PASS')


if __name__=='__main__':
    main()
