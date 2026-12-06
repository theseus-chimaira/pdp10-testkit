#!/usr/bin/env python3
"""Independent field, data packing and guest checks for G3b2.

The POINT matrix checks the full raw six-bit S encoding domain, not
that every such pointer denotes a usable language-level object. The
BYTE value mask is deliberate, while missing fields are errors.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE=0o1000
Y=(1<<18)-1
MASK=(1<<36)-1
OBJ=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
GUEST=runpy.run_path(str(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'))
MODES=(('obj',('-C',)),('obj-fold',('-C','-F')),
       ('file',()),('file-fold',('-F',)),('pipe-fold',('-P','-F')))
IO=('BLKI','DATAI','BLKO','DATAO','CONO','CONI','CONSZ','CONSO')
FIXTURES=(ROOT/'misc/das/dxr-operand-index-v145b.s',
          ROOT/'misc/das/dxr-operand-point-nested-v145b.s')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def obj(p):
    return OBJ['object_data'](OBJ['words'](p))


def enc(op,ac,y,ind=0,x=0):
    return op<<27|ac<<23|ind<<22|x<<18|(y&Y)


def point(size,pos,y,ind=0,x=0):
    return (35-pos)<<30|size<<24|ind<<22|x<<18|(y&Y)


def pack(fields):
    result=[];used=0;word=0
    for width,value in fields:
        if used+width>36:
            result.append(word);used=word=0
        word|=(value&((1<<width)-1))<<(36-used-width)
        used+=width
        if used==36:
            result.append(word);used=word=0
    if used:result.append(word)
    return result


def assemble(das,src,out,flags,log):
    p=subprocess.run([str(das),*flags,'-O',str(out),str(src)],
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
    log.write_text(p.stdout,encoding='ascii',errors='backslashreplace')
    return p.returncode==0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old,new=(p.resolve()/'bin/das' for p in (a.old_prefix,a.prefix))
    tools=new.parent
    parent_path=ROOT/'manifests/PDP6-GCC-DAS-ENCODING-REBASE-20261205-V144.json'
    parent=json.loads(parent_path.read_text())
    require(sha(old)==parent['selection']['new']['das_sha256'],'old compiler tools drift')
    # Matrix images have no optimizer flags; compare actual object words
    # to independent bitfield and packing oracles, not an old encoding.
    matrices=[]
    def matrix(name,lines,expected,relocs=(),old_expected=None):
        d=w/name;d.mkdir();src=d/'matrix.s'
        src.write_text('.text\n'+'\n'.join(lines)+'\n',encoding='ascii')
        result={}
        for tag,das in (('old',old),('new',new)):
            out=d/(tag+'.dobj')
            require(assemble(das,src,out,('-C',),d/(tag+'.log')),name+' failed '+tag)
            r=obj(out)
            exp=old_expected if tag=='old' and old_expected is not None else expected
            require(r['text']==tuple(exp),name+' word mismatch '+tag)
            require(r['relocs']==list(relocs),name+' relocation mismatch '+tag)
            result[tag]=sha(out)
        matrices.append(dict(name=name,words=len(expected),relocations=len(relocs),
            source_sha256=sha(src),expected_sha256=hashlib.sha256(
                b''.join(v.to_bytes(8,'little') for v in expected)).hexdigest(),objects=result))
    fields=list(itertools.product(range(16),range(16),(0,1)))
    matrix('ac-index',
        ['MOVE %o,%s0123(%o)'%(ac,'@' if i else '',x) for ac,x,i in fields],
        [enc(0o200,ac,0o123,i,x) for ac,x,i in fields])
    devs=list(itertools.product(range(0,0o1000,4),range(8)))
    matrix('io-device',
        ['%s %o,@0123(%o)'%(IO[fn],dev,(dev//4+fn)%16) for dev,fn in devs],
        [(7<<33)|((dev//4)<<26)|(fn<<23)|(1<<22)|(((dev//4+fn)%16)<<18)|0o123 for dev,fn in devs])
    # Literal addresses have an explicit relocation; the object Y
    # placeholder is zero. All source occurrences share one literal.
    val=0o12345670123
    n=len(fields)
    matrix('literal-index',
        ['MOVE %o,%s[0%012o](%o)'%(ac,'@' if i else '',val,x) for ac,x,i in fields],
        [enc(0o200,ac,0,i,x) for ac,x,i in fields]+[val],
        [(1,1,1,j,0,n) for j in range(n)],
        [enc(0o200,ac,0,i,0) for ac,x,i in fields]+[val])
    ps=list(itertools.product(range(64),range(-1,36)))
    matrix('point-fields',
        ['POINT %d,@0123(%o),%d'%(s,(s+p)%16,p) for s,p in ps],
        [point(s,p,0o123,1,(s+p)%16) for s,p in ps])
    # Explicit width and low-bit mask are valid for all 36 BYTE widths.
    bfields=[[(s,-1),(s,1),(s,(1<<36)-1)] for s in range(1,37)]
    matrix('byte-width',
        ['.byte '+','.join('(%d)%d'%(s,v) for s,v in f) for f in bfields],
        [v for f in bfields for v in pack(f)])
    # Candidate-only corrected acceptance and exact object fields.
    positive=[
      ('POINT 9,[MOVE 2,3],35',[point(9,35,0),enc(0o200,2,3)],[(1,1,1,0,0,1)]),
      ('POINT 9,@[MOVE 2,3](2),8',[point(9,8,0,1,2),enc(0o200,2,3)],[(1,1,1,0,0,1)]),
      ('.byte ((3+3))1,2',pack([(6,1),(6,2)]),[]),
      ('.byte 9,1,(2*(3+1))255,2',pack([(9,1),(8,255),(8,2)]),[]),
      ('MOVE 1,@ [0123] (2)',[enc(0o200,1,0,1,2),0o123],[(1,1,1,0,0,1)]),
      ('MOVE 1,@POINT 9,0123(2),35',[enc(0o200,1,0o123,1,2)],[]),
    ]
    accepted=[]
    for i,(ins,exp,rel) in enumerate(positive):
        d=w/('positive-%02d'%i);d.mkdir();src=d/'probe.s';out=d/'probe.dobj'
        src.write_text('.text\n'+ins+'\n',encoding='ascii')
        require(assemble(new,src,out,('-C',),d/'new.log'),ins)
        r=obj(out)
        require(r['text']==tuple(exp) and r['relocs']==rel,'positive word/reloc '+ins)
        accepted.append(dict(source=ins,expected=exp,relocs=rel,sha256=sha(out),
            old_accepted=assemble(old,src,d/'old.dobj',('-C',),d/'old.log')))
    invalid=[
       'MOVE 20,0123','MOVE 8,0123','MOVE bogus,0123','MOVE 1junk,0123',
       'MOVE ,0123','MOVE 1,[0123] garbage','MOVE 1,[0123](20)',
       'MOVE 1,[0123](8)','MOVE 1,[0123]+1',
       'MOVE 1,[0123](40000000000000000000000000000000002)',
       'MOVE 1,0123(40000000000000000000000000000000002)',
       'CONO 775,0','CONO 1000,0','CONO bogus,0','CONO 8,0','CONO 124junk,0',
       '.byte (9)','.byte (9)1,(6)','.byte 9,1,,2','.byte 9,1,2,',
       '.byte 9,,1','MOVE 1,POINT bogus,0123,35','MOVE 1,POINT 9,0123,36',
       '.byte (0)1','.byte (37)1','POINT 64,0123,35','POINT 9,0123,36',
       'MOVE 1,0123(20)','MOVE 1,0123(8)',
    ]
    def reject(task):
        i,ins,mode,flags=task
        d=w/('reject-%02d-%s'%(i,mode));d.mkdir();src=d/'probe.s'
        src.write_text('.text\n'+ins+'\nHALT\n',encoding='ascii')
        controls={}
        for tag,das in (('old',old),('new',new)):
            out=d/(tag+'.out')
            controls[tag]=assemble(das,src,out,flags,d/(tag+'.log'))
        require(not controls['new'],'invalid source accepted '+str((ins,mode)))
        return dict(source=ins,mode=mode,**controls)
    with ThreadPoolExecutor(max_workers=8) as pool:
        rejected=list(pool.map(reject,[(i,ins,m,f) for i,ins in enumerate(invalid) for m,f in MODES]))
    # Real target execution of the repaired X and I fields. Reuse the
    # existing independent V1 relocation/transport verifier; its result
    # length is the only use of the fixture-specific EXPECTED global.
    guests=GUEST['guests'];run=GUEST['run'];labels=GUEST['labels']
    expected_values=([0o76543210456,0o76543210456,0o76543210123,0o076],
                     [0o200])
    executions=[]
    for fixture,exp in zip(FIXTURES,expected_values):
        guests.__globals__['EXPECTED']=exp
        for tag,das in (('old',old),('new',new)):
            for mode,flags in MODES:
                d=w/(fixture.stem+'-'+tag+'-'+mode);d.mkdir()
                image=d/'guest.dxr';mapping=d/'guest.map';direct='-C' not in flags
                out=image if direct else d/'guest.dobj'
                cmd=['-B',*flags]
                if direct:cmd+=['-L',str(mapping)]
                ok=assemble(das,fixture,out,cmd,d/'assemble.log')
                if tag=='old' and fixture==FIXTURES[1]:
                    require(not ok,'old nested POINT unexpectedly accepted')
                    executions.append(dict(fixture=fixture.name,version=tag,mode=mode,accepted=False))
                    continue
                require(ok,'guest assembly failed '+str(d))
                if not direct:
                    run([tools/'dlink','-b','01000','-o',image,'-M',mapping,out],d/'link.log')
                address=labels(mapping)['results_v145']+(BASE if direct else 0)
                n,actual=guests(tools,d,image,direct,address)
                bad=[i for i,(x,y) in enumerate(zip(actual,exp)) if x!=y]
                require(bad==([0,2] if tag=='old' else []),'guest oracle '+str((d,actual,exp,bad)))
                executions.append(dict(fixture=fixture.name,version=tag,mode=mode,accepted=True,
                    expected=exp,actual=actual,mismatches=bad,words=n,sha256=sha(image)))
    record=dict(schema='das-operands-v145b',parent_sha256=sha(parent_path),
        source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in ('audit-pdp6-gcc-price-forms-v7.py','test-das-signed-immediate-opaque-skip-v143.py')},
        das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
        old_das_sha256=sha(old),old_das2_sha256=sha(old.with_name('das2')),
        fixtures={p.name:sha(p) for p in FIXTURES},matrices=matrices,
        positive=accepted,negative=rejected,executions=executions,
        tools_sha256={k:sha(tools/k) for k in ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
        source_complete=False,deployment_ready=False)
    with (w/'results-v145b.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('matrix words',sum(x['words'] for x in matrices),'per assembler;',
          len(accepted),'positive controls;',len(rejected),'negative mode controls;',
          sum(x['old'] for x in rejected),'old invalid acceptances;',
          sum(x['accepted'] for x in executions)*2,'guest runs PASS')


if __name__=='__main__':main()
