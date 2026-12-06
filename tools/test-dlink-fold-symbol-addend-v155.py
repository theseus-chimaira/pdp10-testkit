#!/usr/bin/env python3
"""Compare named and local TEXT addends through independent fold maps."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
L = runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run, obj = (L[k] for k in ('sha','require','run','obj'))
words, sixbit = L['O']['words'], L['O']['sixbit']
PARENT = ROOT/'manifests/PDP6-GCC-DLINK-WORD36-ABSOLUTE-REBASE-20261205-V154.json'
HALT = 0o254200000000
H = (1 << 18)-1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    old,new=(p.resolve()/'bin/dlink' for p in (a.old_prefix,a.prefix))
    das=new.with_name('das')
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['dlink'] and
            sha(das)==parent['driver_selection']['as'],'parent tool drift')
    # Original provider offsets 3 and 4 duplicate offsets 1 and 2.
    # The reference symbol can lie before, inside, after, or at TEXT end.
    # Test all target offsets, including end, in both directions.
    def cell(task):
        topology,anchor,target,half,base=task
        d=w/('%s-%d-%d-%s-%06o'%task);d.mkdir()
        expr='anchor%+d'%(target-anchor)
        directive=lambda e: '.word '+(e+',,0123' if half=='lh' else '0456,,'+e)+'\n'
        src=['.text\n.global anchor\n']
        for i,v in enumerate((HALT,0o123,0o456,0o123,0o456,0o777)):
            src.append(('anchor: ' if i==anchor else '')+'.word 0%o\n'%v)
        if anchor==6:src.append('anchor:\n')
        src.append('.data\n'+directive(expr))
        sources={'client':'.text\n.entry start\n.extern anchor\nstart: HALT\n.data\n'+directive(expr),
                 'provider':''.join(src)}
        if topology=='cross':
            sources['copy']='.text\nHALT\n.word 0123\n.word 0456\n'
        paths=[]
        for name,source in sources.items():
            f=d/(name+'.s');f.write_text(source,encoding='ascii')
            o=f.with_suffix('.dobj')
            require(run([das,'-C','-O',o,f],f.with_suffix('.log')),'assembly '+str(f))
            paths.append(o)
        plan=d/'fold.plan'
        plan.write_text('P10FOLD1\nFOLD\t%s\t3\t%s\t1\t2\n'%
                        (paths[1],paths[1 if topology=='same' else 2]),encoding='ascii')
        mapping=(1,2,3,2,3,4,5) if topology=='same' else (1,2,3,6,7,4,5)
        image=[HALT,HALT,0o123,0o456,0o777]
        if topology=='cross':image += [HALT,0o123,0o456]
        nt=len(image)
        v=base+mapping[target]
        word=(v<<18)|0o123 if half=='lh' else (0o456<<18)|v
        image.extend((word,word))
        valid=base!=0 or half=='rh'
        bitmap=0 if base else (1<<(35-nt))|(1<<(34-nt))
        want=[sixbit('DXR')<<18,len(image)<<18,(nt<<18)|sixbit('TX2'),*image,bitmap]
        row=dict(topology=topology,anchor=anchor,target=target,half=half,base=base,
                 valid=valid,expected=want)
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'.dxr');mp=d/(tag+'.map')
            ok=run([link,'-b','%o'%base,'--fold-plan',plan,'-M',mp,'-o',out,*paths],
                   d/(tag+'.log'))
            correct=not valid and not ok and not out.exists() and not mp.exists()
            if valid and ok:
                actual=dict((k,int(v,8)) for k,v in (line.split() for line in mp.read_text().splitlines()))
                correct=list(words(out))==want and actual=={'start':base,'anchor':base+mapping[anchor]}
            require(tag!='new' or correct,str((task,tag,want,list(words(out)) if ok else 'reject')))
            row[tag]=dict(accepted=ok,correct=correct,sha256=sha(out) if ok else None)
        if base==0 and half=='rh':
            out=d/'package.dxr';pkg=d/'package.dobj'
            require(run([new,'--fold-plan',plan,'-o',out,'-R',pkg,'-N','pack','-X','start',*paths],
                        d/'package.log'),'MRES '+str(task))
            payload=obj(pkg)['data']
            require(payload==(sixbit('MRES1 '),len(image)<<18,(1<<18)|1,0,
                              *image,(1<<(34-2*nt))|(1<<(32-2*nt))),
                    'MRES map '+str(task))
            row['mres_sha256']=sha(pkg)
        return row
    jobs=itertools.product(('same','cross'),(0,3,5,6),range(7),('rh','lh'),(0,0o20,0o1000))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,jobs))
    # Out-of-object named TEXT targets must fail with an active fold,
    # but retain existing numeric address arithmetic in an ordinary link.
    negatives=[]
    for delta in (-1,7):
        d=w/('outside-%d'%delta);d.mkdir()
        provider=d/'provider.s';client=d/'client.s'
        provider.write_text('.text\n.global anchor\nanchor: HALT\n.word 0123\n.word 0456\n.word 0123\n.word 0456\n.word 0777\n')
        client.write_text('.text\n.entry start\n.extern anchor\nstart: HALT\n.data\n.word anchor%+d\n'%delta)
        paths=[]
        for src in (client,provider):
            o=src.with_suffix('.dobj');require(run([das,'-C','-O',o,src],src.with_suffix('.log')),'outside assembly');paths.append(o)
        plan=d/'fold.plan';plan.write_text('P10FOLD1\nFOLD\t%s\t3\t%s\t1\t2\n'%(paths[1],paths[1]))
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'-plain.dxr')
            require(run([link,'-b','1000','-o',out,*paths],d/(tag+'-plain.log')),'ordinary link changed')
            require(words(out)[-2]==0o1001+delta,'ordinary target changed')
        out=d/'new-fold.dxr'
        require(not run([new,'-b','1000','--fold-plan',plan,'-o',out,*paths],d/'new-fold.log') and
                not out.exists(),'out-of-range TEXT accepted')
        negatives.append(dict(delta=delta,ordinary_sha256=sha(d/'new-plain.dxr')))
    # Actual target execution of the relocated effective addresses.
    G=L['G']
    guest=G['guests']
    fixture=ROOT/'misc/das'
    sources=[fixture/('dxr-fold-symbol-addend-'+name+'-v155.s')
             for name in ('client','provider')]
    executions=[]
    for mode,flags in (('plain',[]),('fold',['-F'])):
        d=w/('guest-'+mode);d.mkdir()
        paths=[]
        for src in sources:
            out=d/(src.stem+'.dobj')
            require(run([das,'-B','-C',*flags,'-O',out,src],
                        out.with_suffix('.log')),'guest assembly')
            paths.append(out)
        plan=d/'fold.plan'
        plan.write_text('P10FOLD1\nFOLD\t%s\t3\t%s\t1\t2\n'%(paths[1],paths[1]))
        exp=[0o777,0o1010,0o123]
        guest.__globals__['EXPECTED']=exp
        row=dict(mode=mode,expected=exp)
        for tag,link in (('old',old),('new',new)):
            e=d/tag;e.mkdir()
            image=e/'guest.dxr';mp=e/'guest.map'
            require(run([link,'-b','1000','--fold-plan',plan,'-M',mp,
                         '-o',image,*paths],e/'link.log'),'guest link')
            n,actual=guest(new.parent,e,image,False,G['labels'](mp)['results_v155'])
            require((actual==exp)==(tag=='new'),'guest comparison '+str((mode,tag,actual,exp)))
            row[tag]=dict(actual=actual,words=n,sha256=sha(image))
        executions.append(row)
    report=dict(schema='dlink-fold-symbol-addend-v155',parent_sha256=sha(PARENT),
                source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
                old_link_sha256=sha(old),link_sha256=sha(new),das_sha256=sha(das),
                rows=rows,negatives=negatives,executions=executions,
                fixture_sha256={x.name:sha(x) for x in sources},
                oracle_sha256={k:sha(ROOT/'tools'/k) for k in (
                    'test-dlink-lh18-dxr-v149.py','audit-pdp6-gcc-price-forms-v7.py',
                    'test-das-signed-immediate-opaque-skip-v143.py')},
                tools_sha256={k:sha(new.parent/k) for k in (
                    'dlink','das','dxrconvert','pdp6-aap-batch-v1','pdp6')},
                source_complete=False,deployment_ready=False)
    (w/'results-v155.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n',encoding='ascii')
    print(len(rows),'fold cells;',sum('mres_sha256' in r for r in rows),'MRES cells;',
          sum(not r['old']['correct'] for r in rows),'old failures;',len(negatives),'boundary controls;',len(executions)*2*3,'candidate guest comparisons; PASS')


if __name__=='__main__':
    main()
