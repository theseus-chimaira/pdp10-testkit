#!/usr/bin/env python3
"""Check direct TEXT writes against independent image and relocation maps."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-ABSOLUTE-MAP-REBASE-20261205-V156.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,object_words,read,sha,require,run=(
    H[k] for k in ('sixbit','halves','symbol','record','object_words','read','sha','require','run'))
write=H['H']['write']
N=70
HALT=H['HALT']
BASES=(0,0o20,0o1000)
SITES=(0,17,18,35,36,63,64,69)
# A zero section identifies an unrelocated machine register address.
TARGETS=((1,0),(1,15),(1,16),(1,69),(2,0),(3,0),(0,0),(0,15))
OPS=(0o202<<9|0o40,0o200<<9|0o40,0o202<<9|0o41,0o202<<9|0o60)
MODES=(('ordinary',0,0),('pure',0o200000,0),('rt',0o400000,0),
       ('pure-rt',0o600000,0),('mutable',0,0o400000),
       ('pure-mutable',0o200000,0o400000))


def fixture(site,target,op):
    sec,off=target
    text=[HALT]*N
    text[site]=halves(op,0 if sec else off)
    return object_words(1,text,[0],1,[symbol(1,1,'start',0)],
                        [record(1,site,1,sec,0,off)] if sec else [],1)


def expected(site,target,op,base,mode):
    sec,off=target
    name,flags,mutable=mode
    ea=off if not sec else base+off+{1:0,2:N,3:N+1}[sec]
    text=[HALT]*N
    text[site]=halves(op,ea)
    bitmap=[0]*2
    if sec and not base:bitmap[site//36]=1<<(35-site%36)
    write_text=op==OPS[0] and sec==1
    old_write=write_text and (base!=0 or off>=0o20)
    pure=bool(flags&0o200000)
    return not(pure and write_text),not(pure and old_write),[
        sixbit('DXR2  ')&~0o777777,halves(N+1,1|flags),
        halves(N|mutable,sixbit('TX2   ')>>18),*text,0,*bitmap]


def native_header():
    # One mutable fixture, patched at the instruction and relocation
    # site per case. No table of entire generated images in guest RAM.
    words=fixture(0,TARGETS[0],OPS[0])
    def array(name,v):
        return 'static kword_t %s[] = {%s};\n'%(name,','.join('0%oUL'%x for x in v))
    def s6arg(s):
        return [len(s),*(sixbit(s[i:i+6].ljust(6)) for i in range(0,len(s),6))]
    out=array('root_words',words)+array('archive_words',[0])
    for n,s in (('name','DLINK'),('out','-O'),('file','OUT'),
                ('base','-B'),('root','ROOT'),('pure','--PURE')):
        out+=array('arg_'+n,s6arg(s))
    for i,b in enumerate(BASES):out+=array('base_%d'%i,s6arg('%o'%b))
    out+='static kword_t *bases[] = {base_0,base_1,base_2};\n'
    out+=array('sites',SITES)+array('target_sec',[s for s,o in TARGETS])
    out+=array('target_off',[o for s,o in TARGETS])
    out+=array('ops',OPS)
    out+='#define TEXT_WORDS %dU\n#define REL_INDEX %dU\n'%(N,len(words)-3)
    return out


def native(a,w,tools,parent):
    daimos=ROOT.parent/'DAIMOS'
    harness=ROOT/'misc/tools/dlink-pure-relocation-native-v157.c'
    header=w/'dlink-pure-relocation-fixture-v157.h'
    header.write_text(native_header(),encoding='ascii')
    require(sha(a.old_native)==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],
            'old native identity')
    include=[w,daimos/'userland/toolchain',daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in
                ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(tools.parent),PATH=str(tools)+':'+os.environ['PATH'])
    rows=[]
    for tag,source in (('old',a.old_native),('new',a.native_source)):
        d=w/('resident-'+tag);d.mkdir()
        (d/'dlink.c').write_bytes(source.read_bytes())
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (daimos/'userland/toolchain/dobj.c',daimos/'userland/libc/stdlib.c',harness):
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
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit',
                 '--exec-mode','step','--step-limit','100000000','--timeout','90',
                 '--workdir',d/mode,'--name',tag+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,
                               check=True,timeout=110,env=env)
            rows.append(dict(version=tag,mode=mode,assembly_sha256=[sha(x) for x in assemblies],
                             log_sha256=sha(log),passed=True))
            print('PASS resident PURE:',tag,mode,flush=True)
    return dict(rows=rows,fixture_sha256=sha(header),harness_sha256=sha(harness),
                old_source_sha256=sha(a.old_native),source_sha256=sha(a.native_source),
                positive_and_negative_per_mode=8*(8+2+2+1)*2,
                old_failures_per_mode=8*2*2)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','old-native','native-source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--host-only',action='store_true')
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    old=a.old_prefix.resolve()/'bin/dlink';tools=a.prefix.resolve()/'bin';new=tools/'dlink'
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['dlink'],'parent linker identity')
    def cell(task):
        site,target,op,base,mode=task
        d=w/('%d-%d-%d-%o-%o-%s'%(site,*target,op,base,mode[0]));d.mkdir()
        root=d/'root.dobj';write(root,fixture(site,target,op))
        valid,old_valid,want=expected(*task)
        row=dict(site=site,target=target,op=op,base=base,mode=mode[0],valid=valid)
        flags=mode[0].split('-')
        options=[]
        if 'pure' in flags:options+=['--pure']
        if 'rt' in flags:options+=['--rt-required']
        if 'mutable' in flags:options+=['--compressible-mutable']
        for tag,link,accept in (('old',old,old_valid),('new',new,valid)):
            out=d/(tag+'.dxr')
            ok=run([link,'-b','%o'%base,*options,'-o',out,root],d/(tag+'.log'))
            require(ok==accept and out.exists()==accept,'decision '+str((task,tag,ok,accept)))
            if ok:require(read(out)==want,'image '+str(task))
            row[tag]=dict(accepted=ok,sha256=sha(out) if ok else None)
        return row
    jobs=list(itertools.product(SITES,TARGETS,OPS,BASES,MODES[:2]))
    # Cross product of policy flags at a bitmap/stream-window boundary.
    jobs+=list(itertools.product((64,),TARGETS,OPS[:2],BASES,MODES[2:]))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,jobs))
    d=w/'flags-conflict';d.mkdir()
    root=d/'root.dobj';write(root,fixture(0,(0,0),OPS[1]))
    for tag,link in (('old',old),('new',new)):
        out=d/(tag+'.dxr')
        require(not run([link,'--rt-required','--compressible-mutable','-o',out,root],
                        d/(tag+'.log')) and not out.exists(),'incompatible flags')
    count=sum(x['old']['accepted']!=x['new']['accepted'] for x in rows)
    print(len(rows),'host image-mode cells;',count,'old missed TEXT writes; PASS',flush=True)
    resident=None if a.host_only else native(a,w,tools,parent)
    report=dict(schema='dlink-pure-relocation-v157',parent_sha256=sha(PARENT),
                source_sha256=sha(a.source),native_source_sha256=sha(a.native_source),
                tool_sha256=sha(Path(__file__)),old_link_sha256=sha(old),link_sha256=sha(new),
                rows=rows,resident=resident,source_complete=False,deployment_ready=False)
    (w/'results-v157.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    main()
