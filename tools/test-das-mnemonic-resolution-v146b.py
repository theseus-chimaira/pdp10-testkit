#!/usr/bin/env python3
"""Exhaustive exact-name, alias and source-order literal replay.

Freeze the prior spelling inventory as the encoding oracle. Independently
decode the compact alias table and execute the literal-as-data fixture on
both PDP-6 models. No privileged alias is executed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DAS-OPERAND-REBASE-20261205-V145B.json'
ENC=runpy.run_path(str(ROOT/'tools/test-das-base-encoding-v144.py'))
GUEST=runpy.run_path(str(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'))
OBJ=ENC['OBJ']
MODES=(('obj',('-C',)),('obj-fold',('-C','-F')),
       ('file',()),('file-fold',('-F',)),('pipe-fold',('-P','-F')))
CONTEXTS=ENC['CONTEXTS']
FIXTURE=ROOT/'misc/das/dxr-mnemonic-symbol-v146b.s'
BASE=0o1000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def obj(path):
    return OBJ['object_data'](OBJ['words'](path))


def enc(op,ac,y):
    return (op<<27)|(ac<<23)|y


def six(text):
    return sum((ord(c.upper())-32)<<(30-6*i) for i,c in enumerate(text))


def alias_rows(source):
    text=source.split('static int lookup_fixed_ac_alias(',1)[1]
    text=text.split('};',1)[0]
    rows=[]
    for name,value in ENC['entries'](text):
        key=0
        for c in name:
            key=(key<<5)|(ord(c)-64 if c.isalpha() else int(c)+27)
        require(value>>6==key,'bad packed alias key '+name)
        rows.append(dict(name=name,opcode=(0o254,0o255,0o701,0o702)[(value>>4)&3],
                         ac=value&15,kind='fixed',base=name in ENC['EARLY_ALIASES']))
    return rows


def inventory(before,after):
    rows=ENC['inventory'](before)
    require(len(rows)==457,'old domain drift')
    # Ordinary/extra and I/O table bodies must remain byte-identical.
    for start,end in [('das_op_compact[DAS_OP_COMPACT_COUNT]','};'),
                      ('das_op_six[DAS_OP_SIX_COUNT]','};'),
                      ('das_op_info_six[]','};'),
                      ('static int lookup_extra_op_mn(','static int lookup_op('),
                      ('static int lookup_io(','static int opcode_name_known(')]:
        def body(s):
            i=s.index(start)
            return s[i:s.index(end,i)]
        # The I/O function still calls sixbit_mn, now the exact scanner.
        require(body(before)==body(after),'table body drift '+start)
    require(alias_rows(after)==[r for r in rows if r['kind']=='fixed'],
            'alias inventory drift')
    return rows


def assemble(das,src,out,flags,log):
    p=subprocess.run([str(das),*flags,'-O',str(out),str(src)],
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
    log.write_text(p.stdout,encoding='ascii',errors='backslashreplace')
    return p.returncode==0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-source','source','old-prefix','prefix','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old,new=(p.resolve()/'bin/das' for p in (a.old_prefix,a.prefix))
    parent=json.loads(PARENT.read_text())
    require(sha(a.old_source)==parent['source_sha256']['das/das.c'],'old source drift')
    require(sha(old)==parent['driver_selection']['as'],'old binary drift')
    rows=inventory(a.old_source.read_text(),a.source.read_text())
    # All named encodings, exact same independent old-table word oracle.
    def cell(task):
        i,r,context=task
        d=w/('name-%03d-%s'%(i,context));d.mkdir()
        src=d/'probe.s';out=d/'probe.dobj'
        for ea,ind,x in ENC['EA']:
            ins=ENC['spelling'](r,ea)
            for tag,das,spelling in (('old',old,ins),('new',new,ins.lower())):
                src.write_text('.text\n'+ENC['line'](context,spelling)+'\n',encoding='ascii')
                require(assemble(das,src,out,('-C',),d/(tag+'.log')),
                        (r,context,ea,tag))
                ENC['check_word'](out,context,ENC['encoded'](r,ind,x))
        # Both strict profiles must match v144's policy.
        src.write_text('.text\n'+ENC['line'](context,ENC['spelling'](r,ENC['EA'][-1][0]))+'\n',encoding='ascii')
        strict={}
        for profile in ('-B','-K'):
            allowed=r['base'] or (profile=='-K' and r['kind']=='io')
            for tag,das in (('old',old),('new',new)):
                got=assemble(das,src,out,('-C',profile),d/(tag+'-'+profile[1]+'.log'))
                require(got==allowed,(r,context,profile,tag))
                if got:ENC['check_word'](out,context,ENC['encoded'](r,1,7))
            strict[profile]=allowed
        return dict(name=r['name'],context=context,strict=strict)
    tasks=[(i,r,c) for i,r in enumerate(rows) for c in CONTEXTS]
    with ThreadPoolExecutor(max_workers=8) as pool:
        words=list(pool.map(cell,tasks))
    # Every name with a mutable symbol of the same spelling. A named
    # instruction with operands is not a symbol reference.
    def collision(task):
        i,r=task;d=w/('collision-%03d'%i);d.mkdir()
        src=d/'probe.s';out=d/'probe.dobj'
        ins=ENC['spelling'](r,'0123')
        src.write_text('.text\n.set '+r['name']+',3\n MOVE 1,['+ins+']\n',encoding='ascii')
        oldok=assemble(old,src,d/'old.dobj',('-C',),d/'old.log')
        require(assemble(new,src,out,('-C',),d/'new.log'),ins)
        expected=ENC['encoded'](r,0,0)
        ENC['check_word'](out,'literal',expected)
        return dict(name=r['name'],old_accepted=oldok,
                    old_correct=oldok and obj(d/'old.dobj')==obj(out),expected=expected)
    with ThreadPoolExecutor(max_workers=8) as pool:
        collisions=list(pool.map(collision,enumerate(rows)))
    # Invalid spellings across all three instruction contexts and five
    # output modes. Include optimizer-sensitive patterns and directive
    # prefix collisions, but never execute any of these instructions.
    invalid=['MOV1E 1,2','MOVEI1 1,2','MOVEI_ 1,2','CONO0 124,0',
             'JRSTF0 0123','JCRY2 0123','JCRY00 0123','JCRY_ 0123',
             'MOVEM1 1,2','PMOVEMX 1,2','XJRSTFZ 0123','HRLZ_ 1,1',
             'SKIPAX 1,2','ADDI0 1,1','MOVE$I 1,2','JCRY0X 0123']
    neg_tasks=[(i,ins,c,m,f) for i,ins in enumerate(invalid) for c in CONTEXTS for m,f in MODES]
    def negative(task):
        i,ins,c,m,f=task;d=w/('invalid-%02d-%s-%s'%(i,c,m));d.mkdir()
        src=d/'probe.s'
        src.write_text('.text\n MOVEI 1,2\n'+ENC['line'](c,ins)+'\nHALT\n',encoding='ascii')
        out=d/'probe.out'
        a0=assemble(old,src,d/'old.out',f,d/'old.log')
        a1=assemble(new,src,out,f,d/'new.log')
        require(not a1,(ins,c,m,'accepted'))
        return dict(source=ins,context=c,mode=m,old=a0,new=a1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        negatives=list(pool.map(negative,neg_tasks))
    controls=[
        ('.SIXBITX /ABC/',False),('.WARNINGX abc',False),
        ('.SECTION .text',True),('.WARNING test',True),
        ('MOVE 1,[SIXBIT /ABC]',False),('MOVE 1,[SIXBIT /ABC/ junk]',False),
        ('MOVE 1,[SIXBIT /ABCDEFG/]',False),
        ('.macro JEN\n MOVEI 1,1\n.endm\nJEN',False),
        ('.macro MOV1E\n MOVEI 1,1\n.endm\nMOV1E',True),
    ]
    extra=[]
    for i,(ins,want) in enumerate(controls):
        for mode,flags in MODES:
            d=w/('control-%02d-%s'%(i,mode));d.mkdir();src=d/'probe.s'
            src.write_text('.text\n'+ins+'\nHALT\n',encoding='ascii')
            a0=assemble(old,src,d/'old.out',flags,d/'old.log')
            a1=assemble(new,src,d/'new.out',flags,d/'new.log')
            require(a1==want,(ins,mode,a1))
            extra.append(dict(source=ins,mode=mode,old=a0,new=a1,expected=want))
    # Independent source-order scalar oracle for names used as data.
    # This fixture is valid both before and after the repair, but
    # the old bare MOVE literal does not snapshot its mutable symbol.
    bare=w/'bare';bare.mkdir();src=bare/'probe.s'
    src.write_text('.text\n.set MOVE,3\n MOVE 1,[MOVE]\n.set MOVE,4\n MOVE 2,[MOVE]\nHALT\n',encoding='ascii')
    bare_words={}
    for tag,das in (('old',old),('new',new)):
        out=bare/(tag+'.dobj')
        require(assemble(das,src,out,('-C',),bare/(tag+'.log')),tag)
        bare_words[tag]=list(obj(out)['text'])
    require(bare_words['new']==[enc(0o200,1,0),enc(0o200,2,0),enc(0o254,4,0),3,4],
            'bare opcode symbol not snapshotted')
    require(bare_words['old']!=bare_words['new'],'bare old control not reproduced')
    # Same fixture, all five output modes. The old assembler rejects
    # the collision; candidate reads raw aliases without executing them.
    expected=[enc(0o254,0o12,0o123)]*2+[7,8,enc(0o254,0o12,0o123),4,six('JEN'),
                                            enc(0o255,4,0o123),enc(0o255,2,0o123)]
    guests=GUEST['guests'];run=GUEST['run'];labels=GUEST['labels']
    guests.__globals__['EXPECTED']=expected
    executions=[]
    for mode,flags in MODES:
        d=w/('guest-'+mode);d.mkdir();image=d/'guest.dxr';mapping=d/'guest.map'
        direct='-C' not in flags
        out=image if direct else d/'guest.dobj'
        cmd=['-B',*flags]
        if direct:cmd+=['-L',str(mapping)]
        oldok=assemble(old,FIXTURE,d/'old.out',cmd,d/'old.log')
        require(not oldok,'old alias collision unexpectedly accepted')
        require(assemble(new,FIXTURE,out,cmd,d/'new.log'),'candidate guest assembly failed')
        if not direct:
            run([new.parent/'dlink','-b','01000','-o',image,'-M',mapping,out],d/'link.log')
        address=labels(mapping)['results_v146']+(BASE if direct else 0)
        n,actual=guests(new.parent,d,image,direct,address)
        require(actual==expected,(mode,actual,expected))
        executions.append(dict(mode=mode,words=n,actual=actual,image_sha256=sha(image)))
    record=dict(schema='das-mnemonic-resolution-v146b',parent_sha256=sha(PARENT),
        source_sha256=sha(a.source),old_source_sha256=sha(a.old_source),
        old_das_sha256=sha(old),old_das2_sha256=sha(old.with_name('das2')),
        das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
        tool_sha256=sha(Path(__file__)),fixture_sha256=sha(FIXTURE),
        oracle_sha256={k:sha(ROOT/'tools'/k) for k in ('test-das-base-encoding-v144.py','test-das-signed-immediate-opaque-skip-v143.py','audit-pdp6-gcc-price-forms-v7.py')},
        rows=rows,words=words,collisions=collisions,negatives=negatives,controls=extra,
        bare_words=bare_words,executions=executions,expected=expected,
        tools_sha256={k:sha(new.parent/k) for k in ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
        source_complete=False,deployment_ready=False)
    with (w/'results-v146b.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(rows),'spellings;',len(words)*6,'encoding checks;',len(words)*2,'strict checks per version;',
          len(collisions),'collision checks;',sum(not x['old_correct'] for x in collisions),'old collision failures;',
          len(negatives),'invalid checks;',sum(x['old'] for x in negatives),'old invalid acceptances;',
          len(extra),'extra controls;',len(executions)*2*len(expected),'guest comparisons PASS')


if __name__=='__main__':main()
