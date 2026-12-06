#!/usr/bin/env python3
"""Check DXR field/extent boundaries and host XIP eligibility."""
import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-UUO-PAIRED-REBASE-20261205-V159.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,object_words,read,sha,require,run=(
    H[k] for k in ('sixbit','halves','symbol','object_words','read','sha','require','run'))
write=H['H']['write']
HALT=H['HALT']
MAX=0o300000
BSS=0o77777
SPACE=0o1000000
MODES=(('ordinary',0,0),('pure',0o200000,0),('rt',0o400000,0),
       ('pure-rt',0o600000,0),('mutable',0,0o400000),
       ('pure-mutable',0o200000,0o400000))
SHAPES=(
    ('empty',0,0,0,0),
    ('bss-only',0,0,1,0),
    ('text-only',1,0,0,0),
    ('data-only',0,1,0,0),
    ('image-below',MAX-1,0,0,0),
    ('image-at',MAX,0,0,0),
    ('image-above',MAX+1,0,0,0),
    ('text-flag-overlap',0o400000,0,0,0),
    ('mixed-at',MAX//2,MAX//2,0,0),
    ('mixed-above',MAX//2,MAX//2+1,0,0),
    ('bss-below',1,0,BSS-1,0),
    ('bss-at',1,0,BSS,0),
    ('bss-above',1,0,BSS+1,0),
    ('bss-flag-overlap',1,0,0o200000,0),
    ('last-address',1,0,0,SPACE-1),
    ('past-address',2,0,0,SPACE-1),
    ('last-with-bss',1,0,1,SPACE-2),
    ('past-with-bss',1,0,2,SPACE-2),
    ('large-at-end',MAX,0,BSS,SPACE-MAX-BSS),
    ('large-past-end',MAX,0,BSS,SPACE-MAX-BSS+1),
)


def valid(t,d,b,base):
    return 0<t+d<=MAX and b<=BSS and base+t+d+b<=SPACE


def dxr(t,d,b,flags,mutable):
    return [sixbit('DXR2  ')&~0o777777,halves(t+d,(b&BSS)|flags),
            halves(t|mutable,sixbit('TX2   ')>>18),
            *([HALT]*t),*([0]*d),*([0]*((t+d+35)//36))]


def arr(name,words):
    return 'static kword_t %s[] = {%s};\n'%(name,','.join('0%oUL'%v for v in words))


def s6(s):
    return [len(s),*(sixbit(s[i:i+6].ljust(6)) for i in range(0,len(s),6))]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','old-native','native-source','host-source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    tools=a.prefix.resolve()/'bin';old=a.old_prefix.resolve()/'bin/dlink'
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['dlink'],'old host identity')
    require(sha(a.old_native)==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],'old native identity')
    rows=[]
    for name,t,d,b,base in SHAPES:
        folder=w/name;folder.mkdir()
        root=folder/'root.dobj'
        write(root,object_words(1,[HALT]*t,[0]*d,b,[],[]))
        for mode,flags,mutable in MODES:
            opts=['--'+x for x in ('pure','rt-required','compressible-mutable')
                  if (x=='pure' and flags&0o200000) or
                     (x=='rt-required' and flags&0o400000) or
                     (x=='compressible-mutable' and mutable)]
            row=dict(shape=name,text=t,data=d,bss=b,base=base,mode=mode,
                     object_sha256=sha(root))
            for tag,link in (('old',old),('new',tools/'dlink')):
                out=folder/(tag+'-'+mode+'.dxr')
                mp=folder/(tag+'-'+mode+'.map')
                accept=(0<t+d and b<=BSS and base+t+d+b<=SPACE and
                        (not mutable or t+d<=MAX)) if tag=='new' else (
                    0<t+d and t+d+b<SPACE and (not mutable or t+d<=MAX))
                ok=run([link,'-b','%o'%base,*opts,'-M',mp,'-o',out,root],
                       folder/(tag+'-'+mode+'.log'))
                require(ok==accept and out.exists()==ok and mp.exists()==ok,
                        'DXR decision '+str((name,mode,tag,ok,accept)))
                if ok:
                    require(read(out)==dxr(t,d,b,flags,mutable),'DXR encoding '+name)
                    if tag=='new':
                        require(run([tools/'dxrcheck','-q',out],folder/(tag+'-'+mode+'-check.log')),
                                'DXRCHECK compatibility '+name)
                row[tag]=dict(accepted=ok,sha256=sha(out) if ok else None)
            rows.append(row)
    xip=[]
    movei=0o201040000123
    exit_word=0o040000000000
    max_xip=0o4000-0o20
    # Size, entry, origin and permitted instruction forms. The final
    # exit word must match exactly, not merely its opcode.
    shapes=[
        ('one',[exit_word],0,0,0,0o20),
        ('two',[movei,exit_word],0,0,0,0o20),
        ('below',[movei]*(max_xip-2)+[exit_word],0,0,0,0o20),
        ('at',[movei]*(max_xip-1)+[exit_word],0,0,0,0o20),
        ('above',[movei]*max_xip+[exit_word],0,0,0,0o20),
        ('empty',[],0,0,0,0o20),
        ('wrong-entry',[movei,exit_word],0,0,1,0o20),
        ('wrong-origin',[movei,exit_word],0,0,0,0),
        ('data',[movei,exit_word],1,0,0,0o20),
        ('bss',[movei,exit_word],0,1,0,0o20),
        ('indexed',[movei|(1<<18),exit_word],0,0,0,0o20),
        ('indirect',[movei|(0o20<<18),exit_word],0,0,0,0o20),
        ('early-exit',[exit_word,exit_word],0,0,0,0o20),
        ('wrong-exit-ac',[movei,exit_word|(1<<23)],0,0,0,0o20),
        ('wrong-exit-ea',[movei,exit_word|1],0,0,0,0o20),
        ('wrong-exit-index',[movei,exit_word|(1<<18)],0,0,0,0o20),
        ('wrong-exit-indirect',[movei,exit_word|(0o20<<18)],0,0,0,0o20),
        ('wrong-op',[HALT,exit_word],0,0,0,0o20)]
    for name,text,d,b,entry,base in shapes:
        folder=w/('xip-'+name);folder.mkdir();root=folder/'root.dobj'
        syms=[symbol(1,1,'start',entry)] if text else []
        write(root,object_words(1,text,[0]*d,b,syms,[],int(bool(syms))))
        for pure,rt,mutable,package in itertools.product((False,True),repeat=4):
            # All flag combinations for a valid minimal image; isolate
            # each other invalidity using the supported flag combination.
            if name!='two' and (not pure or rt or mutable or package):continue
            opts=['--xip']+(['--pure'] if pure else [])+(['--rt-required'] if rt else [])+(
                ['--compressible-mutable'] if mutable else [])
            valid_xip=name in ('one','two','below','at') and pure and not(rt or mutable or package)
            row=dict(name=name,pure=pure,rt=rt,mutable=mutable,package=package,
                     object_sha256=sha(root))
            for tag,link in (('old',old),('new',tools/'dlink')):
                suffix='%s-%d%d%d%d'%(tag,pure,rt,mutable,package)
                out=folder/(suffix+'.xip');mp=folder/(suffix+'.map');pkg=folder/(suffix+'.dobj')
                cmd=[link,'-b','%o'%base,*opts,'-M',mp,'-o',out]
                if package:cmd+=['-R',pkg,'-N','pack','-X','start']
                ok=run(cmd+[root],folder/(suffix+'.log'))
                require(ok==valid_xip and out.exists()==ok and mp.exists()==ok and not pkg.exists(),
                        'XIP eligibility '+str((name,suffix,ok)))
                if ok:
                    want=[halves(0o54506,0),halves(0o200000,0o20)]+[0]*14+text+[0]*(max_xip-len(text))
                    require(read(out)==want,'XIP image '+name)
                row[tag]=dict(accepted=ok,sha256=sha(out) if ok else None)
            xip.append(row)
    # Native layout is tested at full-size boundaries without allocating
    # image-sized guest RAM. Small end-to-end file cases exercise header
    # emission and the empty-image rejection, in both read modes.
    header=w/'dlink-dxr-limits-fixture-v160.h'
    content=''
    for k,s in (('name','DLINK'),('out','-O'),('file','OUT'),('base','-B'),
                ('root','ROOT'),('pure','--PURE'),('rt','--RT-REQUIRED'),
                ('mutable','--COMPRESSIBLE-MUTABLE')):
        content+=arr('arg_'+k,s6(s))
    content+='static kword_t shapes[][5] = {\n'+''.join(
        '{'+','.join('0%oUL'%v for v in (t,d,b,base,int(valid(t,d,b,base))))+'},\n'
        for _,t,d,b,base in SHAPES)+'};\n'
    content+=arr('empty_root',object_words(1,[],[],0,[],[]))
    content+=arr('small_root',object_words(1,[HALT],[],BSS,[],[]))
    header.write_text(content,encoding='ascii')
    daimos=ROOT.parent/'DAIMOS';harness=ROOT/'misc/tools/dlink-dxr-limits-native-v160.c'
    include=[w,daimos/'userland/toolchain',daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(tools.parent),PATH=str(tools)+':'+os.environ['PATH'])
    builds=[]
    for tag,source in (('old',a.old_native),('new',a.native_source)):
        folder=w/('resident-'+tag);folder.mkdir()
        (folder/'dlink.c').write_bytes(source.read_bytes())
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (daimos/'userland/toolchain/dobj.c',daimos/'userland/libc/stdlib.c',harness):
                asm=folder/(mode+'-'+src.stem+'.s')
                cmd=[tools/'kcc','-Pgnu99','-S','-v=nostats','-x=pdp6','-m=gas']
                if mode=='noopt':cmd.append('-n')
                if tag=='old':cmd.append('-DEXPECT_OLD=1')
                cmd+=['-I'+str(path) for path in [folder]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),
                        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            log=folder/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit','--exec-mode','step',
                 '--step-limit','20000000','--timeout','90','--workdir',folder/mode,
                 '--name',tag+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,
                               check=True,timeout=110,env=env)
            builds.append(dict(version=tag,mode=mode,assembly_sha256=[sha(x) for x in assemblies],
                               log_sha256=sha(log),passed=True))
            print('PASS native DXR limits',tag,mode,flush=True)
    report=dict(schema='dlink-dxr-limits-v160',parent_sha256=sha(PARENT),
                host_source_sha256=sha(a.host_source),native_source_sha256=sha(a.native_source),
                old_native_sha256=sha(a.old_native),old_link_sha256=sha(old),
                link_sha256=sha(tools/'dlink'),tool_sha256=sha(Path(__file__)),
                fixture_sha256=sha(header),harness_sha256=sha(harness),
                rows=rows,xip=xip,builds=builds,source_complete=False,deployment_ready=False)
    (w/'results-v160.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(len(rows),'DXR cells;',sum(r['new']['accepted']!=r['old']['accepted'] for r in rows),
          'old DXR failures;',len(xip),'XIP cells; native layout and header checks PASS')


if __name__=='__main__':
    main()
