#!/usr/bin/env python3
"""G3b1: exhaustive named DAS table encoding and strict-profile checks.

The original v143 table is the encoding oracle (not an ISA legality
oracle). Strict policy changes are explicit; compare the actual old and
new unrestricted words, and exercise each mnemonic in instruction,
WORD and literal contexts. Numeric data is not an instruction spelling.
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

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json'
OBJ = runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
HALF = (1 << 18) - 1
MASK = (1 << 36) - 1
LATER = {'ADJSP', 'ADJBP'}
EARLY_ALIASES = {'JRSTF', 'JEN', 'JFOV', 'JOV', 'JCRY', 'JCRY0', 'JCRY1'}
IO = ('BLKI','DATAI','BLKO','DATAO','CONO','CONI','CONSZ','CONSO')
CONTEXTS = ('instruction','word','literal')
EA = [('0123',0,0),('0123(7)',0,7),('@0123(7)',1,7)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(text, name):
    return text.split(name+' = {',1)[1].split('};',1)[0]


def entries(text):
    return [(n,int(v,8)) for v,n in
            re.findall(r'DAS_W\((\d+)\),?\s*/\* (\w+) \*/',text)]


def inventory(text):
    rows = []
    packed = entries(table(text,'das_op_compact[DAS_OP_COMPACT_COUNT]'))
    six = entries(table(text,'das_op_six[DAS_OP_SIX_COUNT]'))
    info = [int(x,8) for x in re.findall(r'DAS_W\((\d+)\)',table(text,'das_op_info_six[]'))]
    require(len(packed)==364 and len(six)==26 and len(info)==9,'table count')
    ordinary = [(n,v&0o1777) for n,v in packed]
    ordinary += [(n,(info[i//3]>>((2-i%3)*10))&0o1777)
                 for i,(n,_) in enumerate(six)]
    for n,v in ordinary:
        ac = 4 if n=='HALT' else 0 if n in ('IBP','XCT') else 3
        rows.append(dict(name=n,opcode=v&0o777,ac=ac,kind='ordinary',
                         base=not bool(v&0o1000) and n not in LATER))
    extra = text.split('static int lookup_extra_op_mn(',1)[1].split('static int lookup_op(',1)[0]
    ext = [(n,v&0o777) for n,v in entries(extra)]
    ext += [(n,int(v,8)) for v,n in re.findall(r'return (0[0-7]+); /\* (\w+) \*/',extra)]
    require(len(ext)==24,'extra opcode count')
    for n,op in ext:
        rows.append(dict(name=n,opcode=op,ac=3,kind='ordinary',base=False))
    aliases = text.split('static int lookup_fixed_ac_alias(',1)[1].split('static int lookup_io(',1)[0]
    for letters,op,ac in re.findall(r'\{DAS_OP\d\(([^)]+)\),\s*\((0[0-7]+)U << 4\) \| (0[0-7]+)U\}',aliases):
        n=''.join(re.findall(r"'([A-Z])'",letters))
        rows.append(dict(name=n,opcode=int(op,8),ac=int(ac,8),kind='fixed',
                         base=n in EARLY_ALIASES))
    for n,ac in [('JCRY',6),('JCRY0',4),('JCRY1',2)]:
        rows.append(dict(name=n,opcode=0o255,ac=ac,kind='fixed',base=True))
    for i,n in enumerate(IO):
        rows.append(dict(name=n,opcode=0o700,ac=i,kind='io',base=False))
    require(len({x['name'] for x in rows})==len(rows),'duplicate spellings')
    return rows


def encoded(r, ind, x):
    if r['kind']=='io':
        return (7<<33)|((0o124>>2)<<26)|(r['ac']<<23)|(ind<<22)|(x<<18)|0o123
    return (r['opcode']<<27)|(r['ac']<<23)|(ind<<22)|(x<<18)|0o123


def spelling(r, ea):
    n=r['name']
    if r['kind']=='io':
        return '%s 124,%s'%(n,ea)
    if r['kind']=='fixed' or n=='HALT':
        return n+' '+ea
    return '%s %o,%s'%(n,r['ac'],ea)


def line(context, instruction):
    if context=='instruction':
        return instruction
    if context=='word':
        return '.word '+instruction
    return 'MOVE 1,['+instruction+']'


def assemble(das, source, output, flags):
    return subprocess.run([str(das),*flags,'-O',str(output),str(source)],
                          capture_output=True,text=True,timeout=30)


def check_word(output, context, expected):
    d=OBJ['object_data'](OBJ['words'](output))
    if context=='literal':
        require(d['text']==((0o200<<27)|(1<<23),expected)
                and len(d['relocs'])==1,
                'literal placement '+str(d))
        require(d['relocs'][0]==(1,1,1,0,0,1),'literal relocation '+str(d['relocs']))
    else:
        require(d['text']==(expected,) and not d['relocs'],'instruction field '+str(d))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-source','source','old-prefix','prefix','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(parents=True,exist_ok=False)
    old=a.old_prefix.resolve()/'bin/das';new=a.prefix.resolve()/'bin/das'
    parent=json.loads(PARENT.read_text())
    require(sha(a.old_source)==parent['source_sha256']['das/das.c'],'old source drift')
    require(sha(old)==parent['driver_selection']['new']['as_sha256'],'old binary drift')
    rows=inventory(a.old_source.read_text())
    require(inventory(a.source.read_text())==rows,'unexpected encoding table delta')
    # Every name, all three EA forms, all three contexts, both assemblers
    # in unrestricted object mode. Test -B/-K independently at indexed
    # indirect EA, where all instruction fields are nontrivial.
    def cell(task):
        i,r,context=task
        d=w/('%03d-%s'%(i,context));d.mkdir()
        src=d/'probe.s';out=d/'probe.dobj'
        for ea,ind,x in EA:
            src.write_text('.text\n'+line(context,spelling(r,ea))+'\n',encoding='ascii')
            expected=encoded(r,ind,x)
            for das in (old,new):
                q=assemble(das,src,out,['-C'])
                require(q.returncode==0,(r,context,ea,q.stderr))
                check_word(out,context,expected)
        strict={}
        for profile in ('-B','-K'):
            allowed=r['base'] or (profile=='-K' and r['kind']=='io')
            q=assemble(new,src,out,['-C',profile])
            require((q.returncode==0)==allowed,(r,context,profile,q.stderr))
            if allowed:
                check_word(out,context,expected)
            else:
                require('strict DAIMOS V1 mode' in q.stderr,(r,context,profile,q.stderr))
            q=assemble(old,src,out,['-C',profile])
            strict[profile]=dict(old=q.returncode==0,new=allowed)
        return dict(name=r['name'],context=context,strict=strict)
    tasks=[(i,r,c) for i,r in enumerate(rows) for c in CONTEXTS]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(cell,tasks))
    # Noncanonical and alias collisions, raw data exception, early JRST
    # bit combinations. The encoded AC is intentionally not interpreted
    # as a later CPU subfunction for explicit JRST.
    controls=[
        ('ADJBP 0,0123',False),('IBP 1,0123',False),('XCT 1,0123',False),
        *[('JRST %o,0123'%ac,True) for ac in range(16)],
    ]
    ncontrols=[]
    d=w/'controls';d.mkdir()
    for i,(ins,allowed) in enumerate(controls):
        for context in CONTEXTS:
            src=d/('%02d-%s.s'%(i,context))
            src.write_text('.text\n'+line(context,ins)+'\n HALT\n',encoding='ascii')
            for flags in (['-C'],[],['-P']):
                for das,version in ((old,'old'),(new,'new')):
                    output=src.with_suffix('.'+version+('obj' if '-C' in flags else 'pipe' if flags else 'file'))
                    q=assemble(das,src,output,['-B','-F',*flags])
                    if version=='new':
                        require((q.returncode==0)==allowed,(ins,context,flags,q.stderr))
                    else:
                        require(q.returncode==0,(ins,context,flags,q.stderr))
                    ncontrols.append(dict(instruction=ins,context=context,mode=flags,version=version,accepted=q.returncode==0))
    # The strict checker is not a disassembler or execution sandbox.
    raw=[0o133040000123,0o254240000123,0o105140000123,0o140140000123]
    src=d/'raw.s'
    src.write_text('.text\n'+''.join('.word 0%012o\n'%v for v in raw),encoding='ascii')
    for das in (old,new):
        q=assemble(das,src,d/'raw.dobj',['-C','-B'])
        require(q.returncode==0,q.stderr)
        require(OBJ['object_data'](OBJ['words'](d/'raw.dobj'))['text']==tuple(raw),'raw word changed')
    record=dict(schema='das-base-encoding-v144',parent_sha256=sha(PARENT),
                source_sha256=sha(a.source),old_source_sha256=sha(a.old_source),
                das_sha256=sha(new),das2_sha256=sha(new.with_name('das2')),
                old_das_sha256=sha(old),old_das2_sha256=sha(old.with_name('das2')),
                tool_sha256=sha(Path(__file__)),rows=rows,results=results,controls=ncontrols,
                unrestricted_word_checks=len(tasks)*len(EA)*2,
                strict_candidate_checks=len(tasks)*2,strict_baseline_checks=len(tasks)*2,
                raw_words=raw,source_complete=False,deployment_ready=False)
    with (w/'results-v144.json').open('x',encoding='ascii') as f:
        json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print(len(rows),'spellings;',len(tasks)*len(EA)*2,'unrestricted field checks;',
          len(tasks)*2,'strict checks per version;',len(ncontrols),'mode controls PASS')


if __name__=='__main__':
    main()
