#!/usr/bin/env python3
"""G3b2c1: independent quote, packing, literal and relocation tests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-MNEMONIC-REBASE-20261205-V146B.json'
OBJ=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
GUEST=runpy.run_path(str(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'))
FIXTURE=ROOT/'misc/das/dxr-quoted-literal-v147e.s'
MODES=(('obj',('-C',)),('obj-fold',('-C','-F')),
       ('file',()),('file-fold',('-F',)),('pipe-fold',('-P','-F')))
HALF=(1<<18)-1
BASE=0o1000


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def six(s):
    return sum((ord(c.upper())-32 if ' '<=c.upper()<='_' else 0)<<(30-6*i)
               for i,c in enumerate(s))


def ascii7(s,z=False):
    if z:s+='\0'
    return [sum(ord(c)<<(29-7*i) for i,c in enumerate(s[j:j+5]))
            for j in range(0,max(len(s),1),5)]


def enc(op,ac,y=0,i=0,x=0):
    return op<<27|ac<<23|i<<22|x<<18|y


def point(s,pos):
    return (35-pos)<<30|s<<24


def rel(off,target):
    return (1,1,1,off,0,target)


def assemble(das,src,out,flags,log):
    p=subprocess.run([str(das),*flags,'-O',str(out),str(src)],capture_output=True,
                     text=True,timeout=60)
    log.write_text(p.stdout+p.stderr,encoding='ascii',errors='backslashreplace')
    return p.returncode==0


def check(out,mode,expected,relocs):
    if mode.startswith('obj'):
        r=OBJ['object_data'](OBJ['words'](out))
        return r['text']==tuple(expected) and r['relocs']==list(relocs) and not r['data'] and not r['bss']
    w=OBJ['words'](out)
    n=len(expected)
    data=list(expected);bitmap=[0]*((n+35)//36)
    for sec,typ,target,off,sym,add in relocs:
        require((sec,typ,target,sym)==(1,1,1,0),'invalid oracle relocation')
        data[off]=(data[off]&~HALF)|((data[off]+add)&HALF)
        bitmap[off//36]|=1<<(35-off%36)
    return w==tuple([0o447062<<18,n<<18]+data+bitmap)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old,new=(p.resolve()/'bin/das' for p in (a.old_prefix,a.prefix))
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['as'],'old DAS drift')
    # Exact initialized words and relocation positions; no emulator
    # or previous assembler supplies the packing/encoding oracle.
    cases=[
        ('.ascii /[123]/',ascii7('[123]'),[]),
        ('.asciz /[1]/',ascii7('[1]',True),[]),
        ('.sixbit /[1]/',[six('[1]')],[]),
        ('.ascii /A:B;C/ ;comment',ascii7('A:B;C'),[]),
        ('label: .ascii /*A/',ascii7('*A'),[]),
        ('.ascii |A/*B|',ascii7('A/*B'),[]),
        ('.ascii "A\\"B"',ascii7('A\\"B'),[]),
        ('.word SIXBIT /A,B/',[six('A,B')],[]),
        ('.word .SIXBIT /A,B/',[six('A,B')],[]),
        ('.long SIXBIT /A,B/,0123',[six('A,B'),0o123],[]),
        ('MOVE 1,[SIXBIT /[A]/]',[enc(0o200,1),six('[A]')],[rel(0,1)]),
        ('MOVE 1,[SIXBIT /]/]',[enc(0o200,1),six(']')],[rel(0,1)]),
        ('MOVE 1,[SIXBIT /A;:[]/]',[enc(0o200,1),six('A;:[]')],[rel(0,1)]),
        ('MOVE 1,[SIXBIT /*A/]',[enc(0o200,1),six('*A')],[rel(0,1)]),
        ('MOVE 1,[.WORD SIXBIT /A,B/]',[enc(0o200,1),six('A,B')],[rel(0,1)]),
        ('POINT 9,[SIXBIT /],[( /],8',[point(9,8),six('],[( ')],[rel(0,1)]),
        ('MOVE 1,[MOVE 2,[SIXBIT /[A]/]]',
          [enc(0o200,1),enc(0o200,2),six('[A]')],[rel(0,1),rel(1,2)]),
        ('.equ SIXBIT,6\n.word 1+SIXBIT / 2 ;comment',[4],[]),
        ('.equ SIXBIT,6\n.word 1+SIXBIT / 2 / 3 ;comment',[2],[]),
        ('MOVE 1,[1,2]',[enc(0o200,1),1,2],[rel(0,1)]),
        ('MOVE 1,[1,,2]',[enc(0o200,1),(1<<18)|2],[rel(0,1)]),
        ('.long 1,2,3',[1,2,3],[]),
        ('.ascii |/|',ascii7('/'),[]),
        ('.sixbit |/|',[six('/')],[]),
        ('/* comment */ label: .ascii /*A/ ;comment',ascii7('*A'),[]),
    ]
    invalid=[
        '.ascii /A/ garbage','.ascii /A/B/','.ascii /[1]',
        'MOVE 1,[SIXBIT /A]','MOVE 1,[SIXBIT /A/B/]',
        '.word SIXBIT /ABCDEFG/','.word SIXBIT /A/ junk',
        '.ascii |A/*B', 'MOVE 1,[MOVE 2,[SIXBIT /[A]/]',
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
    # Every printable ASCII character other than the chosen delimiter,
    # and every printable SIXBIT character other than that delimiter.
    # No macro expansion/escapes are introduced by this matrix.
    ascii_chars=[chr(c) for c in range(32,127) if c!=ord('/')]
    six_chars=[chr(c) for c in range(32,96) if c!=ord('/')]
    matrices=[]
    for mode,flags in MODES:
        for name,source,expected,relocs in (
            ('ascii', ['.ascii /'+c+'/' for c in ascii_chars],
             [ascii7(c)[0] for c in ascii_chars],[]),
            ('sixbit', ['.sixbit /'+c+'/' for c in six_chars],
             [six(c) for c in six_chars],[]),
            ('literal', ['MOVE 1,[SIXBIT /'+c+'/]' for c in six_chars],
             [enc(0o200,1)]*len(six_chars)+[six(c) for c in six_chars],
             [rel(i,len(six_chars)+i) for i in range(len(six_chars))]),
        ):
            d=w/(name+'-'+mode);d.mkdir();src=d/'matrix.s';out=d/'matrix.out'
            src.write_text('.text\n'+'\n'.join(source)+'\n',encoding='ascii')
            require(assemble(new,src,out,flags,d/'assemble.log') and check(out,mode,expected,relocs),
                    'matrix mismatch '+str(d))
            matrices.append(dict(name=name,mode=mode,words=len(expected),
                                 relocations=len(relocs),sha256=sha(out),source_sha256=sha(src)))
    # Real target execution: transport independent V1 relocation replay
    # to AAP and use the actual DXRCONVERT stream in SIMH.
    guests=GUEST['guests'];run=GUEST['run'];labels=GUEST['labels']
    expected=[six('A;:[]'),six(']([,'),2,ord('*')-32,six('*A'),
              ascii7('[123]')[0],ascii7('A/*B')[0],six('A,B'),ascii7('A:B;C')[0]]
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
        address=labels(mapping)['results_v147']+(BASE if direct else 0)
        n,actual=guests(new.parent,d,image,direct,address)
        require(actual==expected,'guest result mismatch '+str((mode,actual,expected)))
        executions.append(dict(mode=mode,words=n,actual=actual,sha256=sha(image)))
    record=dict(schema='das-quoted-literal-v147e',parent_sha256=sha(PARENT),
        source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in ('audit-pdp6-gcc-price-forms-v7.py','test-das-signed-immediate-opaque-skip-v143.py')},
        das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
        old_das_sha256=sha(old),old_das2_sha256=sha(old.with_name('das2')),
        fixture_sha256=sha(FIXTURE),results=results,matrices=matrices,expected=expected,executions=executions,
        tools_sha256={k:sha(new.parent/k) for k in ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
        source_complete=False,deployment_ready=False)
    with (w/'results-v147e.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(results),'mode controls;',sum(not x['old']['correct'] for x in results),'old failures;',
          sum(x['words'] for x in matrices),'matrix words;',
          sum(x['relocations'] for x in matrices),'matrix relocations;',
          len(executions)*2*len(expected),'guest comparisons PASS')

if __name__=='__main__':main()
