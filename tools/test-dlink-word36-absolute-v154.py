#!/usr/bin/env python3
"""Check imported full-word constants through actual DAS, DARC and DLINK."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-DAS-FORWARD-ASSIGNMENT-REBASE-20261205-V153.json'
L = runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run = (L[k] for k in ('sha','require','run'))
H = runpy.run_path(str(ROOT/'tools/test-dobj3-word36-v65f.py'))
sixbit, halves, symbol, record, object_words, read = (
    H[k] for k in ('sixbit','halves','symbol','record','object_words','read'))
HALF = (1 << 18) - 1
MASK = (1 << 36) - 1
HALT = 0o254200000000
VALUES = (0, 1, HALF, HALF+1, 0o123456765432, 1<<35, MASK)
ADDS = (0, 1, -1, HALF, HALF+1, -(HALF+1), 0o654321777777, -(1<<35))
BASES = (0, 0o20, 0o1000, 0o777000)


def octal(n):
    return ('-' if n < 0 else '')+'0%o'%abs(n)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('old-link','prefix','host-source','native-source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve()
    w.mkdir(parents=True,exist_ok=False)
    tools=a.prefix.resolve()/'bin'
    old,new=a.old_link.resolve(),tools/'dlink'
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['dlink'],'parent linker drift')
    require(sha(tools/'das')==parent['driver_selection']['as'],'assembler drift')
    syms=[symbol(1,1,'start',0),symbol(2,0,'constant',0),
          symbol(2,0,'unused',0)]
    roots={}
    root_src=w/'root.s'
    root_src.write_text('.text\n.entry start\n.extern constant,unused\n'
                        'start: HALT\n.word %WORD36(constant,0)\n.data\n'+
                        ''.join('.word %%WORD36(constant,%s)\n'%octal(n)
                                for n in ADDS[1:]),encoding='ascii')
    rels=[record(1,1,7,0,2,ADDS[0])]+[
        record(2,i,7,0,2,n) for i,n in enumerate(ADDS[1:])]
    want_root=object_words(3,[HALT,0],[0]*(len(ADDS)-1),0,syms,rels,1)
    for mode,flags in (('plain',[]),('fold',['-F'])):
        out=w/(mode+'.dobj')
        require(run([tools/'das','-C',*flags,'-O',out,root_src],
                    out.with_suffix('.log')),'root assembly')
        require(read(out)==want_root,'root WORD36 records')
        roots[mode]=out
    unused_src=w/'unused.s'
    unused_src.write_text('.data\n.global unused\nunused: .word 0123456\n',encoding='ascii')
    unused=w/'unused.dobj'
    require(run([tools/'das','-C','-O',unused,unused_src],w/'unused.log'),'unused')
    providers={}
    for v in VALUES:
        d=w/('provider-%012o'%v)
        d.mkdir()
        src=d/'constant.s'
        src.write_text('.global constant\n.equ constant,%s\n'%octal(v),encoding='ascii')
        provider=d/'constant.dobj'
        require(run([tools/'das','-C','-O',provider,src],d/'assemble.log'),'provider assembly')
        want=object_words(1,[],[],0,[symbol(1,0,'constant',v)],[])
        require(read(provider)==want,'provider value encoding')
        archive=d/'lib.darc'
        require(run([tools/'darc','-o',archive,provider,unused],d/'archive.log'),'archive')
        providers[v]=(provider,archive)
    def cell(task):
        mode,v,base,member,with_map=task
        d=w/('%s-%012o-%06o-%s-%s'%(mode,v,base,member,'map' if with_map else 'nomap'))
        d.mkdir()
        image=[HALT]+[(v+n)&MASK for n in ADDS]
        want=[sixbit('DXR2  ')&~HALF,halves(len(image),0),
              halves(2,sixbit('TX2   ')>>18),*image,0]
        row=dict(mode=mode,value=v,base=base,member=member,map=with_map,expected=want)
        provider=providers[v][member=='archive']
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'.dxr')
            mapping=d/(tag+'.map')
            args=[link,'-b','%o'%base,'-o',out]
            if with_map:
                args+=['-M',mapping]
            ok=run([*args,roots[mode],provider],d/(tag+'.log'))
            correct=ok and read(out)==want
            if correct and with_map:
                fields=dict(line.split() for line in mapping.read_text().splitlines())
                correct=fields=={'start':'%06o'%base,
                                 'constant':('%012o' if v>HALF else '%06o')%v}
            require(tag!='new' or correct,str((task,tag,ok)))
            row[tag]=dict(accepted=ok,correct=correct,sha256=sha(out) if ok else None)
        return row
    jobs=itertools.product(roots,VALUES,BASES,('object','archive'),(False,True))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,jobs))
    # MRES absolute constants require no full-word load relocation.
    # Check every package word, including its zero two-bit bitmap.
    packages=[]
    for v in VALUES:
        for member in ('object','archive'):
            d=w/('mres-%012o-%s'%(v,member))
            d.mkdir()
            image=[HALT]+[(v+n)&MASK for n in ADDS]
            want=[sixbit('MRES1 '),halves(len(image),0),halves(1,1),0,*image,0]
            expect=object_words(1,[],want,0,[symbol(1,2,'pack',0)],[])
            row=dict(value=v,member=member,expected=expect)
            for tag,link in (('old',old),('new',new)):
                out=d/(tag+'.dxr')
                pkg=d/(tag+'.dobj')
                ok=run([link,'-b','0','-o',out,'-R',pkg,'-N','pack','-X','start',
                        roots['plain'],providers[v][member=='archive']],d/(tag+'.log'))
                correct=ok and read(pkg)==expect
                require(tag!='new' or correct,'MRES '+str((v,member,tag)))
                row[tag]=dict(accepted=ok,correct=correct,sha256=sha(pkg) if ok else None)
            packages.append(row)
    # Address relocations and entry fields must not acquire the new
    # whole-word semantics. Relative WORD36 remains fixed-base only.
    negatives=[]
    for name,src in (
        ('rh18','.text\n.entry start\n.extern constant\nstart: MOVE 1,constant\n'),
        ('lh18','.text\n.entry start\n.extern constant\nstart: HALT\n.word constant,,0\n'),
        ('entry','.text\n.entry constant\n.extern constant\nHALT\n'),
        ('relative','.text\n.entry start\nstart: HALT\n.word %WORD36(start,1)\n')):
        d=w/('negative-'+name)
        d.mkdir()
        source=d/'probe.s'
        source.write_text(src,encoding='ascii')
        obj=d/'probe.dobj'
        # DAS requires an entry definition in the root. Build an entry
        # symbol reference explicitly to exercise linker entry validation.
        if name=='entry':
            H['write'](obj,object_words(1,[HALT],[],0,[symbol(2,0,'constant',0)],[],1))
        else:
            require(run([tools/'das','-C','-O',obj,source],d/'assemble.log'),'negative fixture')
        base=0 if name=='relative' else 0o1000
        row=dict(name=name)
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'.dxr')
            ok=run([link,'-b','%o'%base,'-o',out,obj,providers[MASK][0]],d/(tag+'.log'))
            require(not ok and not out.exists(),'invalid address accepted '+name+' '+tag)
            row[tag]=dict(accepted=ok)
        negatives.append(row)
    # Actual PDP-6 guest loads both WORD36 literals and a DATA word.
    fixture=ROOT/'misc/das/dxr-word36-absolute-v154.s'
    G=L['G']
    guest=G['guests']
    executions=[]
    for mode,flags in (('plain',[]),('fold',['-F'])):
        for v in (0o123456765432,MASK):
            d=w/('guest-%s-%012o'%(mode,v))
            d.mkdir()
            obj=d/'guest.dobj'
            image=d/'guest.dxr'
            mapping=d/'guest.map'
            require(run([tools/'das','-B','-C',*flags,'-O',obj,fixture],
                        d/'assemble.log'),'guest assembly')
            require(run([new,'-b','01000','-o',image,'-M',mapping,obj,
                         providers[v][1]],d/'link.log'),'guest link')
            exp=[(v+n)&MASK for n in (1,-1,0,HALF+1)]
            guest.__globals__['EXPECTED']=exp
            n,actual=guest(tools,d,image,False,G['labels'](mapping)['results_v154'])
            require(actual==exp,'guest mismatch '+str((mode,v,actual,exp)))
            executions.append(dict(mode=mode,value=v,expected=exp,actual=actual,
                                   words=n,sha256=sha(image)))
    report=dict(schema='dlink-word36-absolute-v154',parent_sha256=sha(PARENT),
                tool_sha256=sha(Path(__file__)),host_source_sha256=sha(a.host_source),
                native_source_sha256=sha(a.native_source),
                old_link_sha256=sha(old),link_sha256=sha(new),
                tools_sha256={k:sha(tools/k) for k in ('das','darc','dxrconvert','pdp6-aap-batch-v1','pdp6')},
                oracle_sha256={k:sha(ROOT/'tools'/k) for k in
                    ('test-dobj3-word36-v65f.py','test-dlink-lh18-dxr-v149.py',
                     'test-das-signed-immediate-opaque-skip-v143.py')},
                fixture_sha256=sha(fixture),executions=executions,
                rows=rows,packages=packages,negative=negatives,
                source_complete=False,deployment_ready=False)
    (w/'results-v154.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',
                                      encoding='ascii')
    print(len(rows),'DXR cells;',len(packages),'MRES cells;',
          len(negatives),'negative controls;',
          sum(not x['old']['correct'] for x in rows+packages),'old failures;',len(executions)*2*4,'guest comparisons; PASS')


if __name__=='__main__':
    main()
