#!/usr/bin/env python3
"""Check bounded full-word field-store pricing in the old and new cc1."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import itertools
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-SCALAR-PROVENANCE-FINAL-20261205-V177.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='5c18e0ab9029923b9519e911129b0cafe7871fbb307cdcefbdfda3bf5ad04d0b'
CC1='bd4a9ab11bf948d7780d92813e77c3bbbbe44f512517826b870435b8fe5f2ba5'
# name, metadata, address, offset, alignment, scalar flag, volatility
SHAPES=(
    ('full','int','sym',0,36,1,0),
    ('narrow','char','sym',0,36,1,0),
    ('unknown','none','sym',0,36,1,0),
    ('field','field','sym',0,36,1,0),
    ('offset','int','sym',1,36,1,0),
    ('nooffset','int','sym',None,36,1,0),
    ('unaligned','int','sym',0,9,1,0),
    ('indexed','int','idx',0,36,1,0),
    ('volatile','int','sym',0,36,1,1),
    ('unflagged','int','sym',0,36,0,0),
)
FORMS=('masked','plain','subqi','subhi')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def script(arch,opt,bits):
    s="""set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=%s -%s -mlong-long-%dbit probe.c -o probe.s
disable 1
set $int=build_decl(VAR_DECL,0,integer_types[itk_int])
set $char=build_decl(VAR_DECL,0,integer_types[itk_char])
set $field=build_decl(FIELD_DECL,0,integer_types[itk_int])
set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $idx=gen_rtx_REG(SImode,3)
set $r=gen_rtx_REG(SImode,2)
set $h=gen_rtx_REG(HImode,2)
set $q=gen_rtx_REG(QImode,2)
"""%(arch,opt,bits)
    for name,meta,addr,offset,align,flag,vol in SHAPES:
        s+='set $m=gen_rtx_MEM(SImode,$%s)\n'%addr
        if meta!='none':s+='call set_mem_expr($m,$%s)\n'%meta
        if offset is not None:s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%offset
        s+='call set_mem_align($m,%d)\nset $m->frame_related=%d\nset $m->volatil=%d\n'%(align,flag,vol)
        for form in FORMS:
            width=18 if form=='subhi' else 9
            s+='set $f=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))\n'%(width,36-width)
            dest='$f';src='$r'
            if form=='masked':
                s+='set $a=gen_rtx_fmt_ee(AND,SImode,$r,gen_rtx_CONST_INT(VOIDmode,511))\n';src='$a'
            elif form=='subqi':dest='gen_rtx_SUBREG(QImode,$f,3)';src='$q'
            elif form=='subhi':dest='gen_rtx_SUBREG(HImode,$f,2)';src='$h'
            s+='set $s=gen_rtx_fmt_ee(SET,VOIDmode,%s,%s)\n'%(dest,src)
            s+=('printf "ROW %s %s %%d %%d %%d\\n",recog($s,0,0),'
                'pdp10_speed_cost_v6($s,SET),pdp10_combine_pattern_ticks_v8($s,1)\n')%(name,form)
    return s+'quit\n'


def probe(gdb,cc1,d,arch,opt,bits,audit):
    s=script(arch,opt,bits)
    source='int q(int a,int b) { return a/b; }\n'
    if not audit:
        d.mkdir()
        (d/'probe.c').write_text(source,encoding='ascii')
        (d/'probe.gdb').write_text(s,encoding='ascii')
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',d/'probe.gdb',cc1],cwd=d,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
    require((d/'probe.c').read_text()==source and (d/'probe.gdb').read_text()==s,'probe input drift')
    found=re.findall(r'^ROW (\w+) (\w+) (-?\d+) (-?\d+) (-?\d+)$',(d/'gdb.log').read_text(),re.M)
    require([(r[0],r[1]) for r in found]==[(x[0],f) for x in SHAPES for f in FORMS],'probe domain')
    return [dict(shape=n,form=f,recognition=int(r),speed_units=int(c),combine_ticks=int(t))
            for n,f,r,c,t in found]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','old-prefix','old-source','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    require(sha(a.old_source)==prior['source_sha256'][CHANGED],'old source')
    sources=dict(prior['source_sha256']);sources[CHANGED]=SOURCE
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    rel='lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    old=a.old_prefix.resolve()/rel;new=prefix/rel
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(old)==prior['cc1_sha256'] and sha(new)==CC1 and sha(gdb)==prior['gdb_sha256'],'compiler/GDB identity')
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    word=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    byte=runpy.run_path(str(ROOT/'tools/derive-pdp6-byte-price-v1.py'))
    word_count=word['check_old']()+word['check_extended'](word['MANIFEST'])
    model=list(byte['derive']())
    row=next(r for r in model if tuple(r[:6])==('137','core','core',0,0,0))
    dpb=max(int(row[6])+75*8,int(row[7]))
    hrrm=word['word_ticks'](0o542,2,0,0,[(0o1200,None,False)])
    require((dpb,hrrm)==(13167,8216),'reference price')
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    def cell(profile):
        arch,opt,bits=profile
        stem='%s-%s-%d'%profile
        before=probe(gdb,old,w/('old-'+stem),*profile,a.audit)
        after=probe(gdb,new,w/('new-'+stem),*profile,a.audit)
        changes=0
        for x,y in zip(before,after):
            if arch=='pdp6' and opt!='Os' and x['shape']=='full' and x['form']!='plain':
                t=hrrm if x['form']=='subhi' else dpb
                require(x['recognition']>=0 and x['recognition']==y['recognition']
                        and x['speed_units']==x['combine_ticks']==-1
                        and y['combine_ticks']==t and y['speed_units']==(4*t+4350)//4351,
                        'positive price '+str((profile,x,y)))
                changes+=1
            else:
                require(x==y,'unexpected change '+str((profile,x,y)))
        return dict(arch=arch,opt=opt,bits=bits,old=before,new=after,changes=changes,
                    script_sha256=sha(w/('new-'+stem)/'probe.gdb'))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(cell,profiles))
    for f in (Path(__file__),ROOT/'tools/derive-pdp6-word-price-v1.py',
              ROOT/'tools/derive-pdp6-byte-price-v1.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-field-price-v178a',parent_sha256=sha(PARENT),
        source_sha256=sources,tools_sha256=prior['tools_sha256'],
        old_cc1_sha256=sha(old),cc1_sha256=sha(new),gdb_sha256=sha(gdb),
        word_price_samples=word_count,byte_model_components=len(model),
        reference_ticks={'dpb':dpb,'hrrm':hrrm},rows=rows,
        probes=sum(len(r['new']) for r in rows),changed=sum(r['changes'] for r in rows),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report['probes'],'probes per compiler;',report['changed'],'corrected prices;',
          word_count,'word samples;',len(model),'byte model components')

if __name__=='__main__':main()
