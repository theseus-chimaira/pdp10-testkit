#!/usr/bin/env python3
"""Check physical PC-relative spans and folding outside them in DOBJ/DXR.

Each executable is checked by the real AAP Type 166 backend. The old
optimizer fails the forward and backward fixtures. No guest timeout or
result mismatch is accepted.
"""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
audit=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
CASES={
    'forward': '''        jrst .+3
        setz 2,
        move 3,2
        movei 1,42
        movem 1,result
''',
    'backward': '''        movei 4,2
        setz 2,
        move 3,2
        movei 1,42
        sojn 4,.-3
        movem 1,result
''',
    'overlap': '''        jrst .+3
        setz 2,
        move 3,2
        movei 4,2
        setz 2,
        move 3,2
        sojn 4,.-2
        movei 1,42
        movem 1,result
''',
    'skip-target': '''        jrst .+3
        setz 2,
        move 3,2
        caie 2,0
        jrst fail
        movei 1,42
        movem 1,result
''',
    'macro': '''        .macro span
        jrst .+3
        setz 2,
        move 3,2
        movei 1,42
        .endm
        span
        movem 1,result
''',
    'expression': """        .equ distance,3
        jrst .+distance
        setz 2,
        move 3,2
        movei 1,42
        movem 1,result
""",
    'padding': """        movei 6,0
        jrst .+4
        .align 5
        movei 1,42
        movem 1,result
""",

}


def main():
    prefix=Path(os.environ['PDP10_PREFIX']);bin=prefix/'bin';das=bin/'das';dlink=bin/'dlink'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='das-relative-layout-v46.',dir=tmp));print('Evidence:',work,flush=True)
    for name,body in CASES.items():
        src=work/(name+'.s');src.write_text('.text\n.entry start\n.global result\nstart:\n        movei 5,0\n        setz 2,\n        move 3,2\n'+body+'        halt\nfail:   halt\n.data\nresult: .word 0\n',encoding='ascii')
        results=[]
        for mode,flags in [('plain',[]),('fold',['-F'])]:
            tag=name+'-'+mode;obj=work/(tag+'.dobj');image=work/(tag+'.dxr');labels=work/(tag+'.map')
            subprocess.run([das,*flags,'-C','-O',obj,src],check=True)
            subprocess.run([dlink,'-b','01000','-o',image,'-M',labels,obj],check=True)
            words=audit['words'](image);data=audit['object_data'](audit['words'](obj));results.append(len(data['text']))
            addr={s:int(x,8) for s,x in (l.split() for l in labels.read_text().splitlines())}
            req=work/(tag+'.txt');req.write_text('P10RUN_BATCH_V1\n%s\n1000\n%o\n10000\n%o\n'%(image,addr['start'],addr['result']),encoding='ascii')
            output=subprocess.check_output([bin/'pdp6-aap-batch-v1',req],text=True,timeout=20).splitlines()
            assert output[0].startswith('P10RUN_STOP_V1 HALT '),(name,mode,output)
            assert output[1]=='P10RUN_WORD_V1 0 %06o 000000000042'%addr['result'],(name,mode,output)
            # File and pipe phase modes must agree exactly on guarded IR.
            if mode=='fold':
                file,pipe=[work/(tag+'-'+n+'.dxr') for n in ('file','pipe')]
                subprocess.run([das,'-F','-O',file,src],check=True)
                subprocess.run([das,'-F','-P','-O',pipe,src],check=True)
                assert file.read_bytes()==pipe.read_bytes(),name
        if name in ('expression','padding'):
            assert results[1]==results[0],(name,results)
        else:
            assert results[1]<results[0],(name,results)
        print('PASS',name,'text words',*results,flush=True)
    print('%d/%d relative layout cases, DOBJ execution and DXR phase transport PASS'%(len(CASES),len(CASES)))


if __name__=='__main__':
    main()
