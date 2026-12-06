#!/usr/bin/env python3
"""G3b2c2: independent mixed-field, macro and comment boundary replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-QUOTED-REBASE-20261205-V147E.json'
Q=runpy.run_path(str(ROOT/'tools/test-das-quoted-literal-v147e.py'))
G=Q['GUEST']
sha,require,six,ascii7,enc,rel,assemble,check=(Q[k] for k in
    ('sha','require','six','ascii7','enc','rel','assemble','check'))
MODES=Q['MODES']
FIXTURE=ROOT/'misc/das/dxr-mixed-literal-v148c.s'
LOAD='.macro LOAD v\nMOVE 1,\\v\n.endm\n'
EMIT='.macro EMIT v\n.long SIXBIT /A;B/,\\v\n.endm\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old,new=(p.resolve()/'bin/das' for p in (a.old_prefix,a.prefix))
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['as'],'old DAS drift')
    # Layout oracle is independent of literal_image_words and emission.
    cases=[
        ('MOVE 1,[1,SIXBIT /A,B/]',[enc(0o200,1),1,six('A,B')],[rel(0,1)]),
        ('MOVE 1,[1,SIXBIT /,,/]',[enc(0o200,1),1,six(',,')],[rel(0,1)]),
        ('MOVE 1,[1,SIXBIT /]A[/]',[enc(0o200,1),1,six(']A[')],[rel(0,1)]),
        ('.long 1,SIXBIT /*A/',[1,six('*A')],[]),
        ('.long 1,SIXBIT /*A/ /* tail */',[1,six('*A')],[]),
        ('.long 1,SIXBIT /*A*/',[1,six('*A*')],[]),
        ('MOVE 1,[1,SIXBIT /*A*/]',[enc(0o200,1),1,six('*A*')],[rel(0,1)]),
        ('.set SIXBIT,6\nMOVE 1,SIXBIT /*A*/',[enc(0o200,1,6)],[]),
        ('.set SIXBIT,6\nMOVE 1,[MOVE 2,SIXBIT /*A*/]',
         [enc(0o200,1),enc(0o200,2,6)],[rel(0,1)]),
        ('.set SIXBIT,6\nMOVE 1,SIXBIT /*A*/ +2',[enc(0o200,1,8)],[]),
        ('.set X,1\n.set SIXBIT,6\nMOVE 1,[X+1,SIXBIT /X,X/]',
         [enc(0o200,1),2,six('X,X')],[rel(0,1)]),
        ('MOVE 1,[MOVE 2,[1,SIXBIT /A,B/]]',
         [enc(0o200,1),enc(0o200,2),1,six('A,B')],[rel(0,1),rel(1,2)]),
        ('MOVE 1,[1,SIXBIT /A,B/](2)',[enc(0o200,1,x=2),1,six('A,B')],[rel(0,1)]),
        ('MOVE 1,[1,,2]',[enc(0o200,1),(1<<18)|2],[rel(0,1)]),
        ('MOVE 1,[1,2]',[enc(0o200,1),1,2],[rel(0,1)]),
        ('.set X,1\nMOVE 1,[X,SIXBIT /X,X/]\n.set X,2\nMOVE 2,[X,SIXBIT /X,X/]',
         [enc(0o200,1),enc(0o200,2),1,six('X,X'),2,six('X,X')],[rel(0,2),rel(1,4)]),
        (LOAD+'LOAD [SIXBIT /]/]',[enc(0o200,1),six(']')],[rel(0,1)]),
        (LOAD+'LOAD [1,SIXBIT /A,B/](2)',[enc(0o200,1,x=2),1,six('A,B')],[rel(0,1)]),
        (LOAD+'LOAD [1,SIXBIT /*A*/]',[enc(0o200,1),1,six('*A*')],[rel(0,1)]),
        ('.macro M a,b\nMOVE \\a,\\b\n.endm\nM 1,[SIXBIT /],;/]',
         [enc(0o200,1),six('],;')],[rel(0,1)]),
        (EMIT+'EMIT 0123',[six('A;B'),0o123],[]),
        ('.macro A v\n.ascii |A;\\v|\n.endm\nA B',ascii7('A;B'),[]),
        ('.irp V,1\n.long SIXBIT /A;B/,\\V\n.endr',[six('A;B'),1],[]),
        ('.macro M v\n.word \\v ; \\unknown\n.endm\nM 1',[1],[]),
        ('.long 1,SIXBIT /A,B/,2',[1,six('A,B'),2],[]),
        ('.long 1,SIXBIT /*A*/,2',[1,six('*A*'),2],[]),
        ('MOVE 1,[1,SIXBIT /A,B/]\nMOVE 2,[1,SIXBIT /A,B/]',
         [enc(0o200,1),enc(0o200,2),1,six('A,B')],[rel(0,2),rel(1,2)]),
    ]
    invalid=[
        'MOVE 1,[1,2,3]','MOVE 1,[1,2,,3]','MOVE 1,[1,SIXBIT /A/B/]',
        'MOVE 1,[1,SIXBIT /A,B]','MOVE 1,[1,SIXBIT /ABCDEFG/]',
        LOAD+'LOAD [SIXBIT /]/],2',LOAD+'LOAD [SIXBIT /A]',
        '.long 1,SIXBIT /*A','MOVE 1,[1,SIXBIT /A,B/],2',
    ]
    def cell(task):
        i,mode,flags,source,expected,relocs=task
        d=w/('%s-%03d-%s'%('bad' if expected is None else 'case',i,mode));d.mkdir()
        src=d/'probe.s';src.write_text('.text\n'+source+'\n',encoding='ascii')
        row=dict(source=source,mode=mode,expected=expected,relocs=relocs)
        for tag,das in (('old',old),('new',new)):
            out=d/(tag+'.out')
            accepted=assemble(das,src,out,flags,d/(tag+'.log'))
            correct=(not accepted if expected is None else accepted and check(out,mode,expected,relocs))
            row[tag]=dict(accepted=accepted,correct=correct)
            if accepted:row[tag]['sha256']=sha(out)
        require(row['new']['correct'],'candidate mismatch '+str(row))
        return row
    tasks=[(i,m,f,s,e,r) for i,(s,e,r) in enumerate(cases) for m,f in MODES]
    tasks += [(i,m,f,s,None,[]) for i,s in enumerate(invalid) for m,f in MODES]
    with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(cell,tasks))
    chars=[chr(c) for c in range(32,96) if c!=ord('/')]
    matrices=[]
    for mode,flags in MODES:
        for name,source,expected,relocs in (
            ('pair',['MOVE 1,[1,SIXBIT /'+c+'/]' for c in chars],
             [enc(0o200,1)]*len(chars)+[v for c in chars for v in (1,six(c))],
             [rel(i,len(chars)+2*i) for i in range(len(chars))]),
            ('long',['.long 1,SIXBIT /'+c+'/' for c in chars],
             [v for c in chars for v in (1,six(c))],[]),
            ('macro',[LOAD]+['LOAD [1,SIXBIT /'+c+'/]' for c in chars],
             [enc(0o200,1)]*len(chars)+[v for c in chars for v in (1,six(c))],
             [rel(i,len(chars)+2*i) for i in range(len(chars))]),
        ):
            d=w/(name+'-'+mode);d.mkdir();src=d/'matrix.s';out=d/'matrix.out'
            src.write_text('.text\n'+'\n'.join(source)+'\n',encoding='ascii')
            require(assemble(new,src,out,flags,d/'assemble.log') and check(out,mode,expected,relocs),
                    'matrix mismatch '+str(d))
            matrices.append(dict(name=name,mode=mode,words=len(expected),
                                 relocations=len(relocs),sha256=sha(out),source_sha256=sha(src)))
    guests=G['guests'];run=G['run'];labels=G['labels']
    expected=[six(']'),six('A,B'),six('*A*'),enc(0o200,2,6),
              six('X,X'),2,six('*A'),0o123,six('A;B')]
    guests.__globals__['EXPECTED']=expected
    executions=[]
    for mode,flags in MODES:
        d=w/('guest-'+mode);d.mkdir();image=d/'guest.dxr';mapping=d/'guest.map'
        direct='-C' not in flags
        out=image if direct else d/'guest.dobj'
        cmd=['-B',*flags]
        if direct:cmd+=['-L',str(mapping)]
        require(assemble(new,FIXTURE,out,cmd,d/'assemble.log'),'guest assembly failed '+mode)
        if not direct:
            run([new.parent/'dlink','-b','01000','-o',image,'-M',mapping,out],d/'link.log')
        address=labels(mapping)['results_v148']+(Q['BASE'] if direct else 0)
        n,actual=guests(new.parent,d,image,direct,address)
        require(actual==expected,'guest result mismatch '+str((mode,actual,expected)))
        executions.append(dict(mode=mode,words=n,actual=actual,sha256=sha(image)))
    record=dict(schema='das-mixed-literal-v148c',parent_sha256=sha(PARENT),
        source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in ('audit-pdp6-gcc-price-forms-v7.py',
            'test-das-signed-immediate-opaque-skip-v143.py','test-das-quoted-literal-v147e.py')},
        das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
        old_das_sha256=sha(old),old_das2_sha256=sha(old.with_name('das2')),
        fixture_sha256=sha(FIXTURE),results=results,matrices=matrices,expected=expected,executions=executions,
        tools_sha256={k:sha(new.parent/k) for k in ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
        source_complete=False,deployment_ready=False)
    with (w/'results-v148c.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(results),'mode controls;',sum(not x['old']['correct'] for x in results),'old failures;',
          sum(x['words'] for x in matrices),'matrix words;',
          sum(x['relocations'] for x in matrices),'matrix relocations;',
          len(executions)*2*len(expected),'guest comparisons PASS')

if __name__=='__main__':main()
