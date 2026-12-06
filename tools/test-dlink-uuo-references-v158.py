#!/usr/bin/env python3
"""Check exact veneer calls versus address-taking and ordinary definitions."""
import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-PURE-REBASE-20261205-V157.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,object_words,read,sha,require,run=(
    H[k] for k in ('sixbit','halves','symbol','record','object_words','read','sha','require','run'))
write=H['H']['write']
HALT=H['HALT']
CALL=halves(0o260<<9|0o17<<5,0)
UUO=halves(0o40<<9|1,0)
RET=0o263740000000
NAME='dsys_exit'
# Every form specifies the original word, relocation kind and addend.
# Root-defined references use a definition symbol rather than an import.
FORMS={
    'direct':[(1,CALL,2,0)],
    'ac':[(1,CALL^(1<<23),2,0)],
    'index':[(1,CALL|(1<<18),2,0)],
    'indirect':[(1,CALL|(0o20<<18),2,0)],
    'addend':[(1,CALL,2,1)],
    'data-call':[(2,CALL,2,0)],
    'address':[(2,0,2,0)],
    'left':[(2,0o123,4,0)],
    'word':[(2,0,7,0)],
    'mixed':[(1,CALL,2,0),(2,0,2,0)],
    'defined':[(1,CALL,2,0)],
}


def fixtures(form,provider):
    text=[HALT];data=[];rels=[]
    defined=form=='defined'
    for sec,word,kind,add in FORMS[form]:
        v=text if sec==1 else data
        rels.append(record(sec,len(v),kind,0,2,add))
        v.append(word)
    sym=[symbol(1,1,'start',0),symbol(1 if defined else 2,1 if defined else 0,
                                         NAME,len(text) if defined else 0)]
    if defined:text.append(RET)
    root=object_words(3 if form=='word' else 1,text,data,0,sym,rels,1)
    member=object_words(1,[RET],[],0,[symbol(1,1,NAME,0)],[])
    names=H['H']['name_words'](NAME)
    archive=[sixbit('DARC1 '),halves(1,1),halves(3+len(names),len(NAME)),*names,
             len(member),*member]
    return root,member if provider=='object' else archive if provider=='archive' else [0]


def expected(form,provider,base,relax,old=False):
    refs=FORMS[form]
    defined=form=='defined'
    all_direct=form=='direct'
    # Old native resolver ignored every halfword use of a known veneer.
    extracted=provider=='object' or (provider=='archive' and
        (not relax or (form=='word' if old else not all_direct)))
    have=defined or extracted
    text=[HALT];data=[];relative_sites=[]
    nt=1+sum(sec==1 for sec,*_ in refs)
    anchor=base+nt
    for sec,word,kind,add in refs:
        v=text if sec==1 else data
        direct=word==CALL and kind==2 and add==0 and (old or (sec==1 and not defined))
        if relax and direct:
            word=UUO
        else:
            if not have or (not base and kind in (4,7)):
                return []
            value=anchor+add
            if kind==2:
                word=(word&~0o777777)|value
                if not base:relative_sites.append((sec,len(v)))
            elif kind==4:word=(value<<18)|(word&0o777777)
            else:word=value
        v.append(word)
    if have:text.append(RET)
    image=text+data
    bits=0
    for sec,off in relative_sites:
        bits|=1<<(35-(off if sec==1 else len(text)+off))
    return [sixbit('DXR2  ')&~0o777777,len(image)<<18,
            halves(len(text),sixbit('TX2   ')>>18),*image,bits]


def array(name,vs,typ='kword_t'):
    return 'static %s %s[] = {%s};\n'%(typ,name,','.join('0%oUL'%v for v in vs))


def s6arg(s):
    return [len(s),*(sixbit(s[i:i+6].ljust(6)) for i in range(0,len(s),6))]


def native_header(cases):
    out=''
    for k,s in (('name','DLINK'),('out','-O'),('file','OUT'),('base','-B'),
                ('root','ROOT'),('lib','LIB'),('relax','--DAIMOS-UUO-RELAX'),
                ('zero','0'),('fixed','20')):
        out+=array('arg_'+k,s6arg(s))
    for i,c in enumerate(cases):
        for k in ('root','provider','expected','old_expected'):
            out+=array('%s_%d'%(k,i),c[k] or [0])
    out+='struct test_case { kword_t *root, *lib, *want, *old; unsigned int rn, ln, wn, on, base, relax; };\n'
    out+='static struct test_case cases[] = {\n'
    for i,c in enumerate(cases):
        out+='{root_%d,provider_%d,expected_%d,old_expected_%d,%dU,%dU,%dU,%dU,%dU,%dU},\n'%(
            i,i,i,i,len(c['root']),len(c['provider']) if c['has_provider'] else 0,
            len(c['expected']),len(c['old_expected']),c['base'],int(c['relax']))
    return out+'};\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-native','native-source','host-source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    tools=a.prefix.resolve()/'bin'
    parent=json.loads(PARENT.read_text())
    require(sha(tools/'dlink')==parent['driver_selection']['dlink'],'host identity')
    require(sha(a.old_native)==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],'old native identity')
    daimos=ROOT.parent/'DAIMOS'
    cases=[]
    for form,provider,base,relax in itertools.product(FORMS,('none','object','archive'),(0,0o20),(False,True)):
        if form=='defined' and provider!='none':continue
        d=w/('%s-%s-%o-%d'%(form,provider,base,relax));d.mkdir()
        root,lib=fixtures(form,provider)
        inputs=[d/'root.dobj'];write(inputs[0],root)
        if provider!='none':
            inputs.append(d/('lib.darc' if provider=='archive' else 'lib.dobj'));write(inputs[-1],lib)
        want=expected(form,provider,base,relax)
        old=expected(form,provider,base,relax,True)
        out=d/'host.dxr'
        ok=run([tools/'dlink','-b','%o'%base,*(['--daimos-uuo-relax'] if relax else []),
                '-o',out,*inputs],d/'host.log')
        require(ok==bool(want) and out.exists()==ok and (not ok or read(out)==want),
                'host oracle '+str((form,provider,base,relax)))
        cases.append(dict(form=form,has_provider=provider!='none',provider_kind=provider,
            base=base,relax=relax,root=root,provider=lib,expected=want,old_expected=old,
            host_sha256=sha(out) if ok else None))
    # Resident checks retain all forms and provider states at fixed base,
    # plus zero-base direct, address-taking and mixed reference controls.
    resident=[c for c in cases if c['base'] or c['form'] in ('direct','address','mixed')]
    header=w/'dlink-uuo-references-fixture-v158.h'
    header.write_text(native_header(resident),encoding='ascii')
    harness=ROOT/'misc/tools/dlink-uuo-references-native-v158.c'
    include=[w,daimos/'userland/toolchain',daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in ('boot','core','drivers','fs','mm','modules','proc','storage')]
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
            print('PASS resident veneer references:',tag,mode,flush=True)
    count=sum(c['expected']!=c['old_expected'] for c in resident)
    report=dict(schema='dlink-uuo-references-v158',parent_sha256=sha(PARENT),
                source_sha256=sha(a.native_source),old_source_sha256=sha(a.old_native),
                host_source_sha256=sha(a.host_source),tool_sha256=sha(Path(__file__)),
                fixture_sha256=sha(header),harness_sha256=sha(harness),
                tools_sha256={k:sha(tools/k) for k in ('dlink','kcc','p10run','das','pdp6')},
                cases=cases,resident_cases=len(resident),old_failures_per_mode=count,
                rows=rows,source_complete=False,deployment_ready=False)
    (w/'results-v158.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(len(cases),'host cells;',len(resident)*4,'candidate resident cells;',
          count*4,'old resident failures; PASS')


if __name__=='__main__':
    main()
