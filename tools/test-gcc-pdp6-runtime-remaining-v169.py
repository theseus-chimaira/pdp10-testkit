#!/usr/bin/env python3
"""Qualify remaining libgcc contracts without calling data or dummy helpers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PRIOR=M/'PDP6-GCC-RUNTIME-FLOAT-REBASE-20261205-V168.json'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'))
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-tables-v32.py'))
O,sha,require,L=T['O'],T['sha'],T['require'],T['L']
MASK=(1<<36)-1
TABLES=('%BADL6','%BADL7','%BADL8','%BADL9','%BADLH')
STATIC=('%BADX6','%BADX7','%BADX8','%BADX9','%BADXH',
        '__clz_tab','__CTOR_LIST__','__DTOR_LIST__','__udiv_w_sdiv')


def traps(bits):
    pair=T['V']['pair'] if bits==71 else T['Q']['pair']
    for width,suffix in ((36,'si'),(bits,'di')):
        s=1<<(width-1)
        pack=lambda n: (n&MASK,) if width==36 else pair(n)
        for op,args in (
            ('addv',(s-1,1)),('addv',(-s,-1)),
            ('subv',(-s,1)),('subv',(s-1,-1)),
            ('mulv',(s-1,2)),('mulv',(-s,-1)),
            ('negv',(-s,)),('absv',(-s,))):
            yield '__'+op+suffix+str(len(args)+1),tuple(
                w for n in args for w in pack(n))
    yield 'abort',()


def terminal_asm(name,args):
    lines=['.text','.globl main','main:',' movei 1,1',' movem 1,fail_id']
    lines+=[' move %o,[0%o]'%(i,w&MASK) for i,w in enumerate(args,1)]
    lines+=[' pushj 17,'+name,' movei 1,2',' popj 17,',
            '.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(lines)+'\n'


def execute_terminal(bin,d,dxr,addr,env):
    # CRT sets exit=1 on entry; unexpected normal return writes 2.
    # Only the actual abort and CRT may halt in this image.
    labels=('__test_exit','fail_id')
    request=d/'batch-v169.txt'
    request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%
                        (dxr,'\n'.join('%o'%addr[s] for s in labels)))
    out=L['run']([bin/'pdp6-aap-batch-v1',request],d/'aap-v169.log',env).splitlines()
    require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',out[0])),'AAP halt')
    for i,s in enumerate(labels):
        require(out[i+1]=='P10RUN_WORD_V1 %d %06o 000000000001'%(i,addr[s]),'AAP terminal marker')
    image=d/'guest-v169.simh';script=d/'guest-v169.ini'
    L['run']([bin/'dxrconvert','--simh','-b','1000','--no-go',dxr,image],d/'convert.log',env)
    script.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%image+
                      ''.join('echo CHECK %s\nexamine %o\n'%(s,addr[s]) for s in labels)+'quit\n')
    out=L['run']([bin/'pdp6',script],d/'simh-v169.log',env)
    require('HALT instruction, PC: 000000' in out,'SIMH halt')
    for s in labels:
        require(bool(re.search(r'^CHECK '+s+r'\s*\n0*%o:\s+000000000001\s*$'%addr[s],out,re.M)),
                'SIMH terminal marker')


def verify(d,roots,arcs):
    resolved,selected,defs=O['resolve'](
        [O['object_data'](O['words'](f)) for f in roots],arcs)
    tw,dw,bw,addr,image=O['replay_image'](resolved,defs,0o1000)
    dxr=d/'guest.dxr';mp=d/'guest.map'
    require(dict((s,int(v,8)) for s,v in (l.split() for l in mp.read_text().splitlines()))==addr,'map')
    D=T['D']
    want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),
          D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
    require(list(O['words'](dxr))==want and
            O['replay_entry'](resolved,addr,0o1000,tw+dw)==0o1000,'DXR')
    return selected,addr,image[:tw]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work));w.mkdir()
    prior=json.loads(PRIOR.read_text());build=json.loads(T['BUILD'].read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix));env.pop('SIMH_PDP6',None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    crt=w/'crt.dobj';crtsrc=ROOT/'support/crt0-upstream-v1.s'
    L['run']([bin/'das','-F','-C','-O',crt,crtsrc],w/'crt.log',env)
    jobs=[];static=[];tables={}
    helper=ROOT/'misc/compat/gcc-pdp6-runtime-helpers-v32.c'
    for bits in (71,72):
        raw='raw72/' if bits==72 else ''
        for arch in ('base','pdp6'):
            key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
            require(sha(lib/key)==build['archives'][key]['sha256'],'archive drift')
            ar=O['archive'](lib/key)
            R['classify_compatibility'](ar)
            tables[key]=R['table_cases'](ar)
            for name in STATIC:
                off=ar['index'][name]
                m=next(m for m in build['archives'][key]['members'] if m['offset']==off)
                static.append(dict(archive=key,offset=off,symbol=name,
                    member_sha256=m['object_sha256'],
                    contract=('excluded-extended' if name.startswith('%BADX') else
                              'unused-division-stub' if name=='__udiv_w_sdiv' else
                              'data-validated')))
            jobs.extend((bits,arch,key,tag,name,args) for tag,name,args in
                        [('tables','',()),('compat','',()),('noop','__main',())])
            jobs.extend((bits,arch,key,'trap-%02d'%i,n,args)
                        for i,(n,args) in enumerate(traps(bits)))

    def task(job):
        bits,arch,key,tag,name,args=job
        d=w/('%d-%s-%s'%(bits,arch,tag));d.mkdir()
        f=d/'oracle.dobj';src=d/'oracle.s'
        terminal=tag.startswith('trap-')
        if tag=='tables':
            text=R['table_asm'](tables[key]);names=TABLES;vectors=len(tables[key])
        elif tag=='compat':
            # Reuse the historical byte comparator/cache harness.
            # Add the marker required by the common guest oracle.
            c=d/'oracle.c'
            c.write_text(helper.read_text()+'\nvolatile unsigned fail_id;\n',encoding='ascii')
            L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,
                   '-mlong-long-%dbit'%bits,'-O2','-fno-builtin','-fno-common',
                   '-S',c,'-o',src],d/'compile.log',env)
            text=src.read_text();names=('__gcc_bcmp','__clear_cache');vectors=1
        elif tag=='noop':
            text=T['V']['assembly']('__main',[((0o123456,0o654321),(0o123456,0o654321))])
            names=('__main',);vectors=1
        else:
            text=terminal_asm(name,args);names=tuple(dict.fromkeys((name,'abort')));vectors=1
        src.write_text(text,encoding='ascii')
        L['run']([bin/'das','-F','-C','-O',f,src],d/'assemble.log',env)
        arcs={key:O['archive'](lib/key)}
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','01000','-o',d/'guest.dxr',
                  '-M',d/'guest.map',crt,f,lib/key],d/'link.log',env)
        selected,addr,textwords=verify(d,[crt,f],arcs)
        entries=[]
        for symbol in names:
            off=arcs[key]['index'][symbol]
            require((key,off) in selected,'provider '+symbol)
            m=next(m for m in build['archives'][key]['members'] if m['offset']==off)
            entries.append(dict(symbol=symbol,offset=off,member_sha256=m['object_sha256']))
        if terminal:
            halts={0o1000+i for i,v in enumerate(textwords) if v>>23==0o254*16+4}
            require(len(halts)==2 and addr['abort'] in halts,'terminal halt sites')
            execute_terminal(bin,d,d/'guest.dxr',addr,env)
        else:
            L['execute'](bin,d,d/'guest.dxr',addr,0o1000,env)
        version='v169' if terminal else 'v103'
        return dict(archive=key,bits=bits,arch=arch,tag=tag,terminal=terminal,
                    entries=entries,vectors=vectors,selected=[list(x) for x in selected],
                    input_sha256=sha(src),object_sha256=sha(f),
                    image_sha256=sha(d/'guest.dxr'),map_sha256=sha(d/'guest.map'),
                    aap_sha256=sha(d/('aap-'+version+'.log')),
                    simh_sha256=sha(d/('simh-'+version+'.log')))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(task,jobs))
    coverage=[]
    for old in prior['coverage']:
        key,off=old['archive'],old['offset']
        tested={e['symbol'] for r in rows if r['archive']==key
                for e in r['entries'] if e['offset']==off}
        classified={r['symbol']:r['contract'] for r in static
                    if r['archive']==key and r['offset']==off}
        remaining=set(old['remaining_exports'])-tested-set(classified)
        row=dict(old,remaining_exports=sorted(remaining),
                 v169_tested_exports=sorted(tested),v169_classified_exports=classified)
        require(not key.endswith('/libgcc.a') and key!='libgcc.a' or not remaining,
                'unclassified libgcc export '+str((key,remaining)))
        coverage.append(row)
    sources=dict(prior['source_sha256'])
    for f in (Path(__file__),ROOT/'tools/test-gcc-pdp6-runtime-tables-v32.py',
              ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py',helper):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    report=dict(schema='gcc-pdp6-runtime-remaining-g4c3a-v169',
        prior_sha256=sha(PRIOR),tool_sha256=sha(Path(__file__)),source_sha256=sources,
        tools_sha256=prior['tools_sha256'],crt_sha256=sha(crt),
        rows=rows,static=static,coverage=coverage,
        links=len(rows),guest_runs=2*len(rows),
        terminal_links=sum(r['terminal'] for r in rows),
        table_witnesses=sum(r['vectors'] for r in rows if r['tag']=='tables'),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(rows),'links;',2*len(rows),'guest runs;',
          report['terminal_links'],'terminal links;',report['table_witnesses'],'table witnesses')
    print('All libgcc exports accounted for; static exclusions retained.')


if __name__=='__main__':main()
