#!/usr/bin/env python3
"""Execute old and new resident linkers on PDP-6 with independent word files."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-FORWARD-ASSIGNMENT-REBASE-20261205-V153.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,object_words,require,sha=(
    H[k] for k in ('sixbit','halves','symbol','record','object_words','require','sha'))
VALUES,ADDS,BASES,MASK,HALF,HALT=(H[k] for k in ('VALUES','ADDS','BASES','MASK','HALF','HALT'))
HARNESS=ROOT/'misc/tools/dlink-word36-absolute-native-v154.c'


def fixture():
    syms=[symbol(1,1,'start',0),symbol(2,0,'constant',0),
          symbol(2,0,'unused',0)]
    rels=[record(1,1,7,0,2,ADDS[0])]+[
        record(2,i,7,0,2,n) for i,n in enumerate(ADDS[1:])]
    root=object_words(3,[HALT,0],[0]*(len(ADDS)-1),0,syms,rels,1)
    provider=object_words(1,[],[],0,[symbol(1,0,'constant',0)],[])
    unused=object_words(1,[],[0o123456],0,[symbol(1,2,'unused',0)],[])
    # The archive index points to each member's length word.
    names1=H['H']['name_words']('constant')
    names2=H['H']['name_words']('unused')
    off=4+len(names1)+len(names2)
    archive=[sixbit('DARC1 '),halves(2,2),halves(off,8),*names1,
             halves(off+1+len(provider),6),*names2,
             len(provider),*provider,len(unused),*unused]
    const_off=off+1+6
    rs=len(root)-3*len(rels)
    bad=[(rs,record(1,1,2,0,2,0)[0],1),
         (rs,record(1,1,4,0,2,0)[0],1),
         (rs,record(1,1,7,1,2,0)[0],0),
         (4,2,1)]
    def array(name,vs,typ='kword_t'):
        return 'static %s %s[] = {%s};\n'%(typ,name,','.join('0%oUL'%v for v in vs))
    def s6arg(s):
        return [len(s),*(sixbit(s[i:i+6].ljust(6)) for i in range(0,len(s),6))]
    rows=[[sixbit('DXR2  ')&~HALF,halves(1+len(ADDS),0),
           halves(2,sixbit('TX2   ')>>18),HALT,*((v+a)&MASK for a in ADDS),0]
          for v in VALUES]
    out=array('root_words',root)+array('archive_words',archive)+array('values',VALUES)
    for name,val in (('name','DLINK'),('out','-O'),('file','OUT'),
                     ('base','-B'),('map','-M'),('mapfile','MAP'),
                     ('root','ROOT'),('lib','LIB')):
        out+=array('arg_'+name,s6arg(val))
    for i,b in enumerate(BASES):
        out+=array('base_%d'%i,s6arg('%o'%b))
    out+='static kword_t *bases[] = {'+','.join('base_%d'%i for i in range(len(BASES)))+'};\n'
    out+='#define VALUE_COUNT %dU\n#define BASE_COUNT %dU\n'%(len(VALUES),len(BASES))
    out+='#define CONSTANT_OFF %dU\n#define EXPECTED_WORDS %dU\n'%(const_off,len(rows[0]))
    out+='static kword_t expected[VALUE_COUNT][EXPECTED_WORDS] = {\n'
    out+=',\n'.join('{'+','.join('0%oUL'%n for n in r)+'}' for r in rows)+'\n};\n'
    out+='static const char *map_expected[VALUE_COUNT][BASE_COUNT] = {\n'
    out+=',\n'.join('{'+','.join('"start %06o\\r\\nconstant %s\\r\\n"'%
        (b,('%012o' if v>HALF else '%06o')%v) for b in BASES)+'}' for v in VALUES)+'\n};\n'
    out+='#define BAD_COUNT %dU\n'%len(bad)
    out+=array('bad_offsets',[x[0] for x in bad],'unsigned int')
    out+=array('bad_values',[x[1] for x in bad])
    out+=array('bad_bases',[x[2] for x in bad],'unsigned int')
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-source','source','prefix','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    prefix=a.prefix.resolve()
    tools=prefix/'bin'
    daimos=ROOT.parent/'DAIMOS'
    header=w/'dlink-word36-absolute-fixture-v154.h'
    header.write_text(fixture(),encoding='ascii')
    parent=json.loads(PARENT.read_text())
    require(sha(a.old_source)==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],'old native source drift')
    include=[w,daimos/'userland/toolchain',daimos/'userland/libc',prefix/'include']
    include += [daimos/'system/kernel'/x for x in
                ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(prefix),PATH=str(tools)+':'+os.environ['PATH'])
    rows=[]
    for tag,source in (('old',a.old_source),('new',a.source)):
        d=w/tag;d.mkdir()
        (d/'dlink.c').write_bytes(source.read_bytes())
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (daimos/'userland/toolchain/dobj.c',daimos/'userland/libc/stdlib.c',HARNESS):
                asm=d/(mode+'-'+src.stem+'.s')
                cmd=[tools/'kcc','-Pgnu99','-S','-v=nostats','-x=pdp6','-m=gas']
                if mode=='noopt':cmd.append('-n')
                if tag=='old':cmd.append('-DEXPECT_OLD=1')
                cmd+=['-I'+str(path) for path in [d]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),
                                   stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            run=d/mode
            log=d/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit',
                 '--exec-mode','step','--step-limit','30000000','--timeout','45',
                 '--workdir',run,'--name',tag+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,
                               check=True,timeout=60,env=env)
            rows.append(dict(version=tag,mode=mode,assembly_sha256=[sha(x) for x in assemblies],
                             log_sha256=sha(log),passed=True))
            print('PASS resident WORD36 absolute:',tag,mode,flush=True)
    report=dict(schema='dlink-word36-absolute-native-v154',parent_sha256=sha(PARENT),
                tool_sha256=sha(Path(__file__)),fixture_sha256=sha(header),
                harness_sha256=sha(HARNESS),old_source_sha256=sha(a.old_source),
                source_sha256=sha(a.source),dobj_source_sha256=sha(daimos/'userland/toolchain/dobj.c'),
                tools_sha256={k:sha(tools/k) for k in ('kcc','p10run','das','dlink','pdp6')},
                runtime_sources_sha256={k:sha(daimos/'userland/libc'/k)
                    for k in ('stdlib.c','memcpy.s','memset-v1.s')},
                crt_sha256=sha(ROOT/'misc/kcc-regression/semantic-crt0.s'),
                oracle_sha256={k:sha(ROOT/'tools'/k) for k in
                    ('test-dlink-word36-absolute-v154.py','test-dobj3-word36-v65f.py')},
                rows=rows,positive_per_new_mode=2*len(VALUES)*len(BASES),
                negative_per_mode=2*5,old_failures_per_mode=2*4*len(BASES),
                source_complete=False,deployment_ready=False)
    (w/'results-v154.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='ascii')


if __name__=='__main__':
    main()
