#!/usr/bin/env python3
"""Qualify local pointer tables, compatibility contracts and overflow exits.

All execution uses actual archive extraction on AAP and SIMH PDP-6.
Non-required extended tables and the dummy divider are classified,
not promoted to supported callable arithmetic.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'))
TAB=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-tables-v32.py'))
O,sha,require,L,V=T['O'],T['sha'],T['require'],T['L'],T['V']
PRIOR=ROOT/'manifests/PDP6-GCC-RUNTIME-FLOAT-REBASE-20261205-V168.json'
BUILD=T['BUILD']
MASK=(1<<36)-1
HELPER=ROOT/'misc/compat/gcc-pdp6-runtime-helpers-v32.c'
CRT=ROOT/'support/crt0-upstream-v1.s'


def overflow(bits):
    for width,suffix in ((36,'si'),(bits,'di')):
        lo=-(1<<(width-1));hi=-lo-1
        for op,values in (
            ('add',[(hi,1),(lo,-1)]),
            ('sub',[(hi,-1),(lo,1)]),
            ('mul',[(hi,2),(lo,2),(lo,-1)]),
            ('neg',[(lo,)]),('abs',[(lo,)])):
            name='__'+op+'v'+suffix+('2' if len(values[0])==1 else '3')
            for i,vals in enumerate(values):
                pack=(lambda n:(n&MASK,)) if width==36 else (
                    V['pair'] if bits==71 else T['Q']['pair'])
                yield name+'-%d'%i,name,tuple(w for n in vals for w in pack(n))


def terminal_source(symbol,args):
    lines=['.text','.globl main','main:',' setzm fail_id']
    lines+=[' move %o,[0%o]'%(i,w&MASK) for i,w in enumerate(args,1)]
    lines+=[' pushj 17,'+symbol,' movei 1,2',' popj 17,',
            '.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(lines)+'\n'


def execute(bin,d,dxr,addr,env,terminal):
    expected=1 if terminal else 0
    labels=('__test_exit','fail_id')
    request=d/'batch-v169.txt'
    request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%
                       (dxr,'\n'.join('%o'%addr[s] for s in labels)),encoding='ascii')
    L['run']([bin/'pdp6-aap-batch-v1',request],d/'aap.log',env)
    image=d/'guest.simh';script=d/'guest.ini'
    L['run']([bin/'dxrconvert','--simh','-b','1000','--no-go',dxr,image],d/'convert.log',env)
    script.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%image+
                      ''.join('echo CHECK %s\nexamine %o\n'%(s,addr[s]) for s in labels)+'quit\n')
    L['run']([bin/'pdp6',script],d/'simh.log',env)
    return verify_logs(d,addr,expected)


def verify_logs(d,addr,expected):
    a=d/'aap.log';s=d/'simh.log';al=a.read_text().splitlines();sl=s.read_text()
    require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0])),'AAP stop')
    require('HALT instruction, PC: 000000' in sl,'SIMH stop')
    for i,(name,value) in enumerate((('__test_exit',expected),('fail_id',0))):
        require(al[i+1]=='P10RUN_WORD_V1 %d %06o %012o'%(i,addr[name],value) and
                re.search(r'^CHECK '+name+r'\s*\n0*%o:\s+%012o\s*$'%(addr[name],value),sl,re.M),
                'guest result '+str(d))
    return dict(aap_log_sha256=sha(a),simh_log_sha256=sha(s))


def replay(roots,arcs,d,required,terminal):
    objects,selected,defs=O['resolve']([O['object_data'](O['words'](f)) for f in roots],arcs)
    for name in required:
        require(any((k,a['index'][name]) in selected for k,a in arcs.items() if name in a['index']),
                'missing provider '+name)
    tw,dw,bw,addr,image=O['replay_image'](objects,defs,0o1000)
    dxr=d/'guest.dxr';mp=d/'guest.map'
    D=T['D']
    want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),
          D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
    require(list(O['words'](dxr))==want and
            O['replay_entry'](objects,addr,0o1000,tw+dw)==0o1000,'DXR mismatch')
    require({s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())}==addr,'map mismatch')
    if terminal:
        halts={0o1000+i for i,x in enumerate(image[:tw]) if x>>23==0o254*16+4}
        require(len(halts)==2 and addr['abort'] in halts,'unexpected terminal site')
    return addr,dict(image_sha256=sha(dxr),map_sha256=sha(mp),
                     selected=[list(x) for x in selected])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--audit',action='store_true',help='revalidate existing artifacts, do not rerun guests')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PRIOR.read_text());build=json.loads(BUILD.read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env.pop('SIMH_PDP6',None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    arcs={}
    for k,v in build['archives'].items():
        require(sha(lib/k)==v['sha256'],'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    crt=w/'crt.dobj'
    if not a.audit:L['run']([bin/'das','-F','-C','-O',crt,CRT],w/'crt.log',env)
    jobs=[];classified=[];coverage={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            raw='raw72/' if bits==72 else ''
            key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
            ar=arcs[key]
            TAB['classify_compatibility'](ar)
            table=TAB['table_cases'](ar)
            table_names=sorted({r[0] for r in table})
            for name in sorted(set(ar['index'])&(
                 {'__clz_tab','__CTOR_LIST__','__DTOR_LIST__','__udiv_w_sdiv'}|
                 {'%BADX'+s for s in '6789H'})):
                off=ar['index'][name]
                status=('excluded-extended' if name.startswith('%BADX') else
                        'unsupported-dummy' if name=='__udiv_w_sdiv' else
                        'validated-data')
                classified.append(dict(archive=key,offset=off,symbol=name,status=status))
                coverage[key,off,name]=status
            jobs.append((bits,arch,key,'tables',TAB['table_asm'](table),table_names,False,len(table),'asm'))
            jobs.append((bits,arch,key,'helpers',HELPER.read_text()+'\nint fail_id;\n',
                         ['__gcc_bcmp','__clear_cache'],False,1,'c'))
            jobs.append((bits,arch,key,'main-noop',V['assembly']('__main',[((123,456),(123,456))]),
                         ['__main'],False,1,'asm'))
            for tag,sym,args in list(overflow(bits))+[('abort','abort',())]:
                jobs.append((bits,arch,key,tag,terminal_source(sym,args),
                             sorted(set((sym,'abort'))),True,1,'asm'))
    def task(job):
        bits,arch,key,tag,src,names,terminal,n,kind=job
        d=w/('%d-%s-%s'%(bits,arch,tag))
        f=d/('oracle.'+('c' if kind=='c' else 's'));o=d/'oracle.dobj'
        libc=('raw72/' if bits==72 else '')+'freestanding/libp10c-v2.a'
        providers={libc:arcs[libc],key:arcs[key]}
        if not a.audit:
            d.mkdir();f.write_text(src,encoding='ascii')
            cmd=[bin/'das','-F','-C','-O',o,f] if kind=='asm' else [
                bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,
                '-std=c99','-O2','-fno-builtin','-ffreestanding','-c',f,'-o',o]
            L['run'](cmd,d/'assemble.log',env)
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',crt,o,lib/libc,lib/key],d/'link.log',env)
        require(f.read_text()==src,'oracle drift')
        addr,link=replay([crt,o],providers,d,names,terminal)
        logs=verify_logs(d,addr,int(terminal)) if a.audit else execute(bin,d,d/'guest.dxr',addr,env,terminal)
        return dict(archive=key,bits=bits,arch=arch,tag=tag,names=names,terminal=terminal,
                    witnesses=n,input_sha256=sha(f),object_sha256=sha(o),**link,**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,jobs))
    for r in rows:
        key=r['archive']
        for name in r['names']:
            off=arcs[key]['index'][name]
            if r['terminal']:status='terminal-exercised'
            elif r['tag']=='tables':status='local-table-exercised'
            else:status='direct-compat-exercised'
            coverage[key,off,name]=status
    cumulative=[]
    for c in prior['coverage']:
        key,off=c['archive'],c['offset']
        done={name:status for (k,o,name),status in coverage.items() if (k,o)==(key,off)}
        remaining=sorted(set(c['remaining_exports'])-set(done))
        cumulative.append(dict(c,compatibility=done,remaining_exports=remaining))
    require(all(not c['remaining_exports'] for c in cumulative if c['archive'].endswith('libgcc.a')),
            'remaining libgcc export')
    sources=dict(prior['source_sha256'])
    for f in (Path(__file__),HELPER,ROOT/'tools/test-gcc-pdp6-runtime-tables-v32.py',
              ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    report=dict(schema='gcc-pdp6-runtime-compat-g4c3a-v169',
        prior_sha256=sha(PRIOR),build_sha256=sha(BUILD),tool_sha256=sha(Path(__file__)),
        source_sha256=sources,tools_sha256=prior['tools_sha256'],crt_sha256=sha(crt),
        rows=rows,classified=classified,coverage=cumulative,
        links=len(rows),guest_runs=2*len(rows),
        terminal_cases=sum(r['terminal'] for r in rows),
        table_witnesses=sum(r['witnesses'] for r in rows if r['tag']=='tables')*2,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',report['links'],'links;',report['guest_runs'],'guest runs;',
          report['terminal_cases'],'terminal links;',report['table_witnesses'],'table witnesses')


if __name__=='__main__':main()
