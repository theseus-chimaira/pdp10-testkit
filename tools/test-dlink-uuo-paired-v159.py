#!/usr/bin/env python3
"""Check exact veneer calls versus address-taking and ordinary definitions."""
import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import re

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REBASE-20261205-V158.json'
H=runpy.run_path(str(ROOT/'tools/test-dlink-word36-absolute-v154.py'))
sixbit,halves,symbol,record,object_words,read,sha,require,run=(
    H[k] for k in ('sixbit','halves','symbol','record','object_words','read','sha','require','run'))
write=H['H']['write']
HALT=H['HALT']
CALL=halves(0o260<<9|0o17<<5,0)
UUO=halves(0o40<<9|1,0)
RET=0o263740000000
NAME='dsys_exit'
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



def make_case(name,opcode,index,order,provider,base):
    # The LH record owns the opcode half even if its final value equals
    # the original PUSHJ. A whole-instruction rewrite is not permitted.
    paired=order!='single'
    created=order.startswith('created-')
    extended=order.startswith('dobj3-') or order.startswith('created-dobj3-')
    text=[HALT,0 if created else CALL,HALT] if paired else [HALT,CALL]
    data=[0] if paired else []
    syms=[symbol(1,1,'start',0),symbol(2,0,name,0)]
    rh=record(1,1,2,0,2,0)
    rels=[rh]
    if paired:
        syms.append(symbol(1,0,'left',CALL>>18))
        lh=record(1,1,4,0,3,0)
        extra=record(1,2,1,1,0,0)
        dr=record(2,0,2,0,3,0)
        rels={'rh-first':[rh,dr,lh,extra],
              'lh-first':[lh,dr,rh,extra],
              'unordered-rh':[rh,extra,dr,lh],
              'unordered-lh':[lh,extra,dr,rh],
              'dobj3-rh-first':[rh,lh,extra,dr],
              'dobj3-lh-first':[lh,rh,extra,dr],
              'created-dobj3-rh-first':[rh,lh,extra,dr],
              'created-dobj3-lh-first':[lh,rh,extra,dr]}[order]
    root=object_words(3 if extended else 1,text,data,0,syms,rels,1)
    member=object_words(1,[RET],[],0,[symbol(1,1,name,0)],[])
    names=H['H']['name_words'](name)
    lib=member if provider=='object' else [sixbit('DARC1 '),halves(1,1),
          halves(3+len(names),len(name)),*names,len(member),*member] if provider=='archive' else [0]
    def image(legacy, native=False):
        t=text[:];d=data[:];bits=0
        # The old relaxation predicate consumes a paired call as if it
        # owned the entire word, and suppresses archive extraction.
        if paired and (not legacy or created):
            if provider=='none':return []
            t[1]=CALL| (base+len(t))
            if not base:bits|=1<<34
            if created and native and legacy and order.endswith('lh-first'):
                t[1]=halves(opcode<<9|index,0)
                bits=0
        else:
            t[1]=halves(opcode<<9|index,0)
            if paired and (order.endswith('rh-first') or order=='unordered-rh'):t[1]=CALL
        if paired:
            t[2]=HALT|base
            d[0]=CALL>>18
            if not base:bits|=1<<33
        if provider=='object' or (paired and (not legacy or created) and provider=='archive'):t.append(RET)
        return [sixbit('DXR2  ')&~0o777777,(len(t)+len(d))<<18,
                halves(len(t),sixbit('TX2   ')>>18),*t,*d,bits]
    return root,lib,image(False),image(True),image(True,True)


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
    daimos=ROOT.parent/'DAIMOS'
    syscall=(daimos/'userland/libc/syscall.s').read_text()
    table={name:(int(op,8),int(bool(ix))) for name,op,ix in
           re.findall(r'^(dsys_\w+):\s+uuo (0[0-7]+),0(\(1\))?\s*\n\s+popj 17,',syscall,re.M)}
    dispatch=(daimos/'system/kernel/proc/syscall_dispatch_pdp6.s').read_text()
    require('native_sys_dtfs_format:' in dispatch and 'Preserve the legacy' in dispatch,
            'legacy format syscall contract drift')
    # Preserve the existing explicit unsupported legacy syscall result.
    table['dsys_dtfs_format']=(0o65,1)
    for source in (a.host_source,a.native_source):
        actual={n:(int(op,8),int(ix)) for n,op,ix in
            re.findall(r'\{ "(dsys_\w+)",\s+(0[0-7]+)U[L]?,\s*([01])U[L]? \}',source.read_text())}
        require(actual==table,'veneer table drift '+str(source))
    require(len(table)==29,'veneer table size')
    cases=[]
    jobs=[(name,op,ix,'single',provider,base) for name,(op,ix) in sorted(table.items())
          for provider,base in itertools.product(('none','object','archive'),(0,0o20))]
    jobs += [('dsys_exit',0o40,1,order,provider,base)
             for order,provider,base in itertools.product(
               ('rh-first','lh-first','unordered-rh','unordered-lh',
                'dobj3-rh-first','dobj3-lh-first',
                'created-dobj3-rh-first','created-dobj3-lh-first'),
               ('none','object','archive'),(0,0o20))]
    for i,(name,op,ix,order,provider,base) in enumerate(jobs):
        d=w/('case-%03d'%i);d.mkdir()
        root,lib,want,oldhost,oldwant=make_case(name,op,ix,order,provider,base)
        inputs=[d/'root.dobj'];write(inputs[0],root)
        if provider!='none':
            inputs.append(d/('lib.darc' if provider=='archive' else 'lib.dobj'));write(inputs[-1],lib)
        case=dict(name=name,order=order,has_provider=provider!='none',provider_kind=provider,
            base=base,relax=True,root=root,provider=lib,expected=want,old_expected=oldwant,old_host_expected=oldhost)
        for tag,link,expected in (('new',tools/'dlink',want),('old',old,oldhost)):
            out=d/(tag+'.dxr')
            ok=run([link,'-b','%o'%base,'--daimos-uuo-relax','-o',out,*inputs],d/(tag+'.log'))
            require(ok==bool(expected) and out.exists()==ok and (not ok or read(out)==expected),
                    'host oracle '+str((i,name,order,provider,base,tag)))
            case[tag+'_sha256']=sha(out) if ok else None
        cases.append(case)
    # Exercise every veneer in one resident link instead of paying the
    # full process initialization cost for each independent name. The
    # host matrix above still checks each name and provider independently.
    table_cases=[]
    for base in (0,0o20):
        d=w/('table-%o'%base);d.mkdir()
        names=sorted(table)
        syms=[symbol(1,1,'start',0)]+[symbol(2,0,n,0) for n in names]
        rels=[record(1,i+1,2,0,i+2,0) for i in range(len(names))]
        root=object_words(1,[HALT]+[CALL]*len(names),[],0,syms,rels,1)
        want=[sixbit('DXR2  ')&~0o777777,(len(names)+1)<<18,
              halves(len(names)+1,sixbit('TX2   ')>>18),HALT,
              *(halves(table[n][0]<<9|table[n][1],0) for n in names),0]
        write(d/'root.dobj',root)
        for tag,link in (('old',old),('new',tools/'dlink')):
            out=d/(tag+'.dxr')
            require(run([link,'-b','%o'%base,'--daimos-uuo-relax','-o',out,
                         d/'root.dobj'],d/(tag+'.log')) and read(out)==want,
                    'batched veneer table')
        table_cases.append(dict(name='all-veneers',order='table',has_provider=False,
            provider_kind='none',base=base,relax=True,root=root,provider=[0],
            expected=want,old_expected=want,old_host_expected=want,
            new_sha256=sha(d/'new.dxr'),old_sha256=sha(d/'old.dxr')))
    cases+=table_cases
    paired=[c for c in cases if c['order'] not in ('single','table')]
    resident=table_cases+paired
    # Every pairing is covered by the optimized build. The unoptimized
    # build covers every ordering at fixed base via archive extraction,
    # and samples absence and explicit providers independently.
    groups={'opt':resident,'noopt':table_cases+[c for c in paired if
        (c['base']!=0 and c['provider_kind']=='archive') or
        (c['order']=='rh-first' and c['base']==0 and c['provider_kind'] in ('none','object'))]}
    headers={}
    for mode,cells in groups.items():
        d=w/('fixture-'+mode);d.mkdir()
        header=d/'dlink-uuo-paired-fixture-v159.h'
        header.write_text(native_header(cells),encoding='ascii')
        headers[mode]=header

    harness=ROOT/'misc/tools/dlink-uuo-paired-native-v159.c'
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
                cmd+=['-I'+str(path) for path in [d,headers[mode].parent]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),
                        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            log=d/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit',
                 '--exec-mode','step','--step-limit','50000000','--timeout','90',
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
    report=dict(schema='dlink-uuo-paired-v159',parent_sha256=sha(PARENT),
                source_sha256=sha(a.native_source),old_source_sha256=sha(a.old_native),
                host_source_sha256=sha(a.host_source),tool_sha256=sha(Path(__file__)),
                fixture_sha256={k:sha(v) for k,v in headers.items()},harness_sha256=sha(harness),
                tools_sha256={k:sha(tools/k) for k in ('dlink','kcc','p10run','das','pdp6')},
                cases=cases,veneer_table=table,resident_cases={k:len(v) for k,v in groups.items()},
                old_failures_per_mode={k:sum(c['expected']!=c['old_expected'] for c in v) for k,v in groups.items()},
                rows=rows,source_complete=False,deployment_ready=False)
    (w/'results-v159.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(len(cases),'host cells;',sum(len(v)*2 for v in groups.values()),'candidate resident cells;',
          sum(2*sum(c['expected']!=c['old_expected'] for c in v) for v in groups.values()),'old resident failures; PASS')


if __name__=='__main__':
    main()
