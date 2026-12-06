#!/usr/bin/env python3
"""Check the host address-only absolute import map contract."""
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
PARENT = ROOT/'manifests/PDP6-GCC-DLINK-FOLD-ADDEND-REBASE-20261205-V155.json'
H = (1 << 18)-1
HALT = 0o254200000000


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','source','work'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    w=a.work.resolve();w.mkdir(exist_ok=False)
    old,new=(v.resolve()/'bin/dlink' for v in (a.old_prefix,a.prefix))
    das=new.with_name('das')
    parent=json.loads(PARENT.read_text())
    require(sha(old)==parent['driver_selection']['dlink'] and
            sha(das)==parent['driver_selection']['as'],'parent identity')
    roots={}
    for mode in ('rh','lh','both','word'):
        d=w/mode;d.mkdir()
        src=d/'root.s';o=d/'root.dobj'
        expr={'rh':'0456,,target','lh':'target,,0123',
              'both':'target,,target','word':'%WORD36(target,0777777)'}[mode]
        src.write_text('.text\n.entry start\n.extern target\nstart: HALT\n.data\n.word '+expr+'\n')
        require(run([das,'-C','-O',o,src],d/'assemble.log'),'fixture assembly')
        roots[mode]=o
    def cell(task):
        mode,value,base,spacing=task
        d=w/('%s-%06o-%06o-%s'%task);d.mkdir()
        mp=d/'imports.map'
        content={'plain':'target %o\n'%value,
                 'space':' \t\r\n target\t%012o \r\n\n'%value,
                 'eof':'target %o'%value,
                 'split':'target\n%o\n'%value}[spacing]
        mp.write_bytes(content.encode('ascii'))
        expected={'rh':0o456<<18|value,'lh':value<<18|0o123,
                  'both':value<<18|value,'word':value+H}[mode]
        want=[sixbit('DXR')<<18,2<<18,(1<<18)|sixbit('TX2'),HALT,expected,0]
        row=dict(mode=mode,value=value,base=base,spacing=spacing)
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'.dxr');mapping=d/(tag+'.map')
            require(run([link,'-b','%o'%base,'-A',mp,'-o',out,'-M',mapping,
                         roots[mode]],d/(tag+'.log')),'valid map '+str(task))
            require(list(words(out))==want,'image mismatch '+str(task))
            actual={k:int(v,8) for k,v in (line.split() for line in mapping.read_text().splitlines())}
            require(actual=={'start':base,'target':value},'symbol map mismatch')
            row[tag]=sha(out)
        require(row['old']==row['new'],'valid behavior drift')
        if base==0 and spacing=='plain':
            pkg=d/'pack.dobj';out=d/'package.dxr'
            require(run([new,'-A',mp,'-o',out,'-R',pkg,'-N','pack','-X','start',
                         roots[mode]],d/'package.log'),'MRES absolute')
            require(obj(pkg)['data']==(sixbit('MRES1 '),2<<18,(1<<18)|1,0,
                                       HALT,expected,0),'MRES payload')
            row['mres_sha256']=sha(pkg)
        return row
    jobs=itertools.product(roots,(0,1,0o20,H-1,H),(0,0o20,0o1000),
                           ('plain','space','eof','split'))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,jobs))
    bad={
        'non-octal':b'broken xyz\n','missing-value':b'broken',
        'suffix':b'broken 12xyz\n','digit8':b'broken 128\n',
        'digit9':b'broken 9\n','sign-plus':b'broken +1\n',
        'sign-minus':b'broken -0\n','negative':b'broken -1\n',
        'wide':b'broken 1000000\n','wide36':b'broken 777777777777\n',
        'overflow':b'broken 1'+b'0'*80+b'\n',
        'long-name':b'a'*64+b' 1\n','nul-name':b'bro\x00ken 1\n',
        'nul-value':b'broken 1\x00\n','non-ascii':b'bro\xffken 1\n',
        'dangling-after-pair':b'other 1 trailing\n',
        'duplicate':b'target 1\n',
    }
    negative=[]
    for name,suffix in bad.items():
        d=w/('bad-'+name);d.mkdir()
        # The valid target must not survive a bad, otherwise unused entry.
        mp=d/'imports.map';mp.write_bytes(b'target 123\n'+suffix)
        row=dict(name=name)
        for tag,link in (('old',old),('new',new)):
            out=d/(tag+'.dxr');mapping=d/(tag+'.map')
            ok=run([link,'-b','1000','-A',mp,'-o',out,'-M',mapping,
                    roots['rh']],d/(tag+'.log'))
            row[tag]=dict(accepted=ok,output=out.exists(),map=mapping.exists())
            require(tag!='new' or (not ok and not out.exists() and not mapping.exists()),
                    'malformed map accepted '+name)
        negative.append(row)
    # Valid empty maps, multiple maps, maximum name length and duplicate
    # definitions across input maps are independent controls.
    d=w/'multiple';d.mkdir()
    first=d/'first.map';second=d/'second.map';empty=d/'empty.map'
    empty.write_bytes(b' \r\n\t')
    first.write_text('a'*63+' 000000\n')
    second.write_text('target 123\n')
    for tag,link in (('old',old),('new',new)):
        out=d/(tag+'.dxr')
        require(run([link,'-A',empty,'-A',first,'-A',second,'-o',out,roots['rh']],
                    d/(tag+'.log')),'multiple maps')
        require(words(out)[-2]==(0o456<<18)|0o123,'multiple image')
    require(sha(d/'old.dxr')==sha(d/'new.dxr'),'multiple-map drift')
    report=dict(schema='dlink-absolute-map-v156',parent_sha256=sha(PARENT),
                source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
                old_link_sha256=sha(old),link_sha256=sha(new),das_sha256=sha(das),
                oracle_sha256=sha(ROOT/'tools/test-dlink-lh18-dxr-v149.py'),
                rows=rows,negative=negative,multiple_sha256=sha(d/'new.dxr'),
                source_complete=False,deployment_ready=False)
    (w/'results-v156.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(len(rows),'valid maps;',sum('mres_sha256' in x for x in rows),'MRES cases;',
          len(negative),'negative cases;',sum(x['old']['accepted'] for x in negative),
          'old malformed-map acceptances; PASS')


if __name__=='__main__':
    main()
