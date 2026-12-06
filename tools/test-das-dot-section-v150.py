#!/usr/bin/env python3
"""Independent dot section identity and multi-object link oracle (G3c2a)."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-LH18-REBASE-20261205-V149.json'
L=runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
Q=runpy.run_path(str(ROOT/'tools/test-das-quoted-literal-v147e.py'))
O=L['O']
sha,require,run,obj,expected=(L[k] for k in ('sha','require','run','obj','expected'))
H=L['H']
HALT=L['HALT']
ENC=Q['enc']
SECTIONS={1:'text',2:'data',3:'bss'}
HEAD=('.text\n.entry start\n.global start\nstart: HALT\n'
      'ta: .word 0\n.data\nda: .word 0\n.bss\nba: .block 2\n')
PAD='.text\n.long 1,2,3\n.data\n.long 4,5\n.bss\n.block 3\n'
MODES=(('plain',()),('fold',('-F',)))


def relocation(sec,kind,target,off,add):
    return sec,kind,target,off,0,add


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old,new=(p.resolve()/'bin/das' for p in (a.old_prefix,a.prefix))
    link=new.parent/'dlink'
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['as'],'old DAS drift')
    require(sha(link)==parent['driver_selection']['dlink'],'linker drift')
    pad=w/'pad.s';pad.write_text(PAD,encoding='ascii')
    padobj=w/'pad.dobj'
    require(run([new,'-C','-O',padobj,pad],w/'pad.log'),'pad')
    other=obj(padobj)
    require(other['text']==(1,2,3) and other['data']==(4,5) and other['bss']==3 and not other['relocs'],'pad oracle')
    cases=[]
    # Construct expected object words and relocation records independently
    # of the old flattened address and the new section-selection code.
    for sec in (1,2):
        off=2 if sec==1 else 1
        for delta in (-4,-2,-1,1,4,8):
            expr='.%s0%o'%('+' if delta>=0 else '-',abs(delta))
            add=off+delta
            for form,stmt,word,kind in (
                ('word','.word '+expr,0,1),
                ('move','MOVE 1,'+expr,ENC(0o200,1),1),
                ('index','MOVE 1,@'+expr+'(2)',ENC(0o200,1,i=1,x=2),1),
                ('point','POINT 9,'+expr+',35',9<<24,1),
                ('lh','.word '+expr+',,0123',0o123,3),
                ('rh','.word 0456,,'+expr,0o456<<18,1)):
                cases.append((f'{SECTIONS[sec]}-{form}-{delta:+d}',
                    HEAD+'.'+SECTIONS[sec]+'\n'+stmt+'\n',
                    (HALT,0)+( (word,) if sec==1 else ()),
                    (0,)+( (word,) if sec==2 else ()),2,
                    [relocation(sec,kind,sec,off,add)]))
        cases.append((SECTIONS[sec]+'-long',HEAD+'.'+SECTIONS[sec]+'\n.long .-4,.-4\n',
            (HALT,0)+((0,0) if sec==1 else ()),(0,)+((0,0) if sec==2 else ()),2,
            [relocation(sec,1,sec,off,off-4),relocation(sec,1,sec,off+1,off-3)]))
    for target in (1,2,3):
        at={1:2,2:1,3:2}[target]
        for kind,delta in itertools.product(('set','equ'),(-4,0,4)):
            expr='.' if delta==0 else '.%s0%o'%('+' if delta>0 else '-',abs(delta))
            for loc in (1,2):
                off=2 if loc==1 else 1
                cases.append((f'{kind}-{SECTIONS[target]}-{SECTIONS[loc]}-{delta:+d}',
                    HEAD+'.'+SECTIONS[target]+'\n.'+kind+' X,'+expr+'\n.'+SECTIONS[loc]+'\n.word X\n',
                    (HALT,0)+((0,) if loc==1 else ()),(0,)+((0,) if loc==2 else ()),2,
                    [relocation(loc,1,target,off,at+delta)]))
    # Literal evaluation dot belongs to the pool, even when the referring
    # instruction is emitted in DATA.
    cases.extend([
        ('data-literal',HEAD+'.data\nMOVE 1,[.-4]\n',
            (HALT,0,0),(0,ENC(0o200,1)),2,
            [relocation(1,1,1,2,-2),relocation(2,1,1,1,2)]),
        ('nested-literal',HEAD+'.data\nMOVE 1,[MOVE 2,[.-5]]\n',
            (HALT,0,ENC(0o200,2),0),(0,ENC(0o200,1)),2,
            [relocation(1,1,1,2,3),relocation(1,1,1,3,-2),relocation(2,1,1,1,2)]),
        ('set-literal',HEAD+'.data\n.set X,.-3\nMOVE 1,[X]\n',
            (HALT,0,0),(0,ENC(0o200,1)),2,
            [relocation(1,1,2,2,-2),relocation(2,1,1,1,2)]),
        ('text-end-if','.text\n.entry start\n.global start\nstart: HALT\n'
            '.if .-start-1\n.error wrong\n.endif\n.data\n.word 0\n',
            (HALT,),(0,),0,[]),
        ('data-end-if',HEAD+'.data\n.if .-da-1\n.error wrong\n.endif\n.word 0\n',
            (HALT,0),(0,0),2,[]),
        ('data-end-rept',HEAD+'.data\n.rept .-da\n.word 7\n.endr\n',
            (HALT,0),(0,7),2,[]),
        ('text-end-rept',HEAD+'.text\n.rept .-ta\n.word 7\n.endr\n',
            (HALT,0,7),(0,),2,[]),
        ('data-cancel',HEAD+'.data\n.word .-da\n',(HALT,0),(0,1),2,[]),
        ('text-cancel',HEAD+'.text\n.word .-ta\n',(HALT,0,1),(0,),2,[]),
        ('numeric-local-long','.text\n.entry start\n.global start\nstart: HALT\n'
            '%L1: .word 0\n.long .1,.1+1\n',
            (HALT,0,0,0),(),0,[relocation(1,1,1,2,1),relocation(1,1,1,3,2)]),
        ('numeric-local-literal','.text\n.entry start\n.global start\nstart: HALT\n'
            '%L1: .word 0\nMOVE 1,[.1]\n',
            (HALT,0,ENC(0o200,1),0),(),0,[relocation(1,1,1,2,3),relocation(1,1,1,3,1)]),
    ])
    def cell(task):
        case,mode,flags=task
        name,src,tw,dw,bw,rels=case
        d=w/(name+'-'+mode);d.mkdir()
        source=d/'probe.s';source.write_text(src,encoding='ascii')
        row=dict(name=name,mode=mode,source_sha256=sha(source),relocs=rels,
                 text=tw,data=dw,bss=bw,links=[])
        for tag,das in (('old',old),('new',new)):
            out=d/(tag+'.dobj')
            ok=run([das,'-C',*flags,'-O',out,source],d/(tag+'.log'))
            correct=False
            if ok:
                try:
                    r=obj(out)
                    correct=(r['text']==tw and r['data']==dw and r['bss']==bw
                             and sorted(r['relocs'])==sorted(rels))
                except ValueError:
                    correct=False
            row[tag]=dict(accepted=ok,correct=correct)
            if ok:row[tag]['sha256']=sha(out)
        require(row['new']['correct'],'candidate object mismatch '+str(row))
        root=obj(d/'new.dobj')
        # Fixed-base links at two bases and two object orders;
        # additionally check representable base-zero RH-only output.
        for base,reverse in itertools.product((0o20,0o1000), (False,True)):
            objects=[other,root] if reverse else [root,other]
            paths=[padobj,d/'new.dobj'] if reverse else [d/'new.dobj',padobj]
            oracle,left,right=expected(objects,O['definitions'](objects),base)
            image=d/('link-%o-%d.dxr'%(base,reverse))
            require(not left and not right and run([link,'-b','0%o'%base,'-o',image,*paths],
                   image.with_suffix('.log')),'fixed link '+str(image))
            require(O['words'](image)==oracle,'linked image mismatch '+str(image))
            row['links'].append(dict(base=base,reverse=reverse,sha256=sha(image)))
        if all(r[1]==1 for r in rels):
            objects=[other,root]
            oracle,left,right=expected(objects,O['definitions'](objects),0)
            image=d/'relative.dxr'
            require(not left and run([link,'-o',image,padobj,d/'new.dobj'],image.with_suffix('.log'))
                    and O['words'](image)==oracle,'relative link '+str(image))
            row['links'].append(dict(base=0,reverse=True,sha256=sha(image)))
        return row
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,[(c,m,f) for c in cases for m,f in MODES]))
    bad=[]
    for sec,anchor in ((1,'da'),(2,'ta'),(3,'ta')):
        for mode,flags in MODES:
            d=w/('bad-'+SECTIONS[sec]+'-'+mode);d.mkdir()
            src=d/'probe.s'
            src.write_text(HEAD+'.'+SECTIONS[sec]+'\n.set X,.-'+anchor+'\n.text\n.word X\n',encoding='ascii')
            result={}
            for tag,das in (('old',old),('new',new)):
                result[tag]=run([das,'-C',*flags,'-O',d/(tag+'.dobj'),src],d/(tag+'.log'))
            require(not result['new'],'invalid cross-section difference accepted')
            bad.append(dict(section=sec,mode=mode,**result))
    # Direct V1 DXR uses one contiguous layout, so retain its old output
    # for representative valid dot/conditional/assignment expressions.
    direct=[]
    for name in ('set-literal','text-end-if','data-end-if','data-end-rept','text-end-rept'):
        src=w/(name+'-plain/probe.s')
        for mode,flags in (('file',()),('fold',('-F',)),('pipe',('-F','-P'))):
            d=w/('direct-'+name+'-'+mode);d.mkdir()
            for tag,das in (('old',old),('new',new)):
                require(run([das,*flags,'-O',d/(tag+'.dxr'),src],d/(tag+'.log')),'direct '+str(d))
            require(sha(d/'old.dxr')==sha(d/'new.dxr'),'direct byte drift '+str(d))
            direct.append(dict(name=name,mode=mode,sha256=sha(d/'new.dxr')))
    # Real target execution, including the raw dot-prefix bug in V1
    # images and the cross-object section-base bug in DOBJ links.
    fixture=ROOT/'misc/das/dxr-dot-section-v150a.s'
    G=L['G'];guest=G['guests'];base=0o1000
    executions=[]
    for mode,flags in Q['MODES']:
        is_direct='-C' not in flags
        dat=base+14+(0 if is_direct else 3)
        exp=[dat-1]*3+[9<<24|dat-1,base+14,dat-1]
        guest.__globals__['EXPECTED']=exp
        row=dict(mode=mode,expected=exp)
        for tag,das in (('old',old),('new',new)):
            d=w/('guest-'+mode+'-'+tag);d.mkdir()
            image=d/'guest.dxr';mapping=d/'guest.map'
            out=image if is_direct else d/'guest.dobj'
            cmd=[das,'-B',*flags]
            if is_direct:cmd+=['-L',mapping]
            require(run(cmd+['-O',out,fixture],d/'assemble.log'),'guest assembly')
            if not is_direct:
                require(run([link,'-b','01000','-o',image,'-M',mapping,out,padobj],
                            d/'link.log'),'guest link')
            result_address=G['labels'](mapping)['results_v150']+(base if is_direct else 0)
            n,actual=guest(new.parent,d,image,is_direct,result_address)
            require((actual==exp)==(tag=='new'),'guest comparison '+str((mode,tag,actual,exp)))
            row[tag]=dict(actual=actual,words=n,sha256=sha(image))
        executions.append(row)
    record=dict(schema='das-dot-section-v150a',parent_sha256=sha(PARENT),
        source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
        das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
        old_das_sha256=sha(old),link_sha256=sha(link),
        pad_sha256=sha(padobj),rows=rows,negative=bad,direct=direct,
        fixture_sha256=sha(fixture),executions=executions,
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in (
            'test-dlink-lh18-dxr-v149.py','test-das-quoted-literal-v147e.py',
            'audit-pdp6-gcc-price-forms-v7.py','test-das-signed-immediate-opaque-skip-v143.py')},source_complete=False,deployment_ready=False)
    with (w/'results-v150.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(rows),'object cells;',sum(not r['old']['correct'] for r in rows),'old failures;',
          sum(len(r['links']) for r in rows),'linked images;',len(bad),'negative and',
          len(direct),'direct controls;',len(executions)*2*6,'candidate guest comparisons PASS')

if __name__=='__main__':main()
