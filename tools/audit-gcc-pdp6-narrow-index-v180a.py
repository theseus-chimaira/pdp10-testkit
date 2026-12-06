#!/usr/bin/env python3
"""Check word-printed indexed narrow stores in actual cc1.

The metadata controls distinguish mode from declaration precision.
Numerical references are nominal core-target timing envelopes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-INDEX-STORE-FINAL-20261205-V179B.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='b599fca45c8b88ed2033ba9d0cde992551ce048473556b2948473e8dffee11a9'
CC1='e50266310f74544d2973a543f7f8f38af40b60cb207d982a09eec359406a78ee'
ADDRS=(
    ('symbol','$sym',None),
    ('reg','$idx',0),
    ('frame','$frame',0),
    ('plus1','$p1',1),
    ('plus2','$p2',2),
    ('plus16','$p16',16),
    ('minus1','$pm1',-1),
    ('ac0','$zero',None),
    ('indirect','$ind',None),
    ('symbolindex','$psym',None),
    ('absolute','gen_rtx_CONST_INT(VOIDmode,1024)',None),
)
ATTRS=('normal','volatile','noexpr','fullword','field','offset','nooffset','unaligned')
MODES=('QI','HI')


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
set $rQI=gen_rtx_REG(QImode,2)
set $rHI=gen_rtx_REG(HImode,2)
set $tQI=build_decl(VAR_DECL,0,integer_types[itk_char])
set $tHI=build_decl(VAR_DECL,0,integer_types[itk_short])
set $fQI=build_decl(FIELD_DECL,0,integer_types[itk_char])
set $fHI=build_decl(FIELD_DECL,0,integer_types[itk_short])
set $int=build_decl(VAR_DECL,0,integer_types[itk_int])
set $idx=gen_rtx_REG(SImode,3)
set $frame=gen_rtx_REG(SImode,14)
set $zero=gen_rtx_REG(SImode,0)
set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
"""%(arch,opt,bits)
    for name,y in (('p1',1),('p2',2),('p16',16),('pm1',-1)):
        s+='set $%s=gen_rtx_fmt_ee(PLUS,SImode,$frame,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(name,y)
    s+="""set $ind=gen_rtx_MEM(SImode,$idx)
set $psym=gen_rtx_fmt_ee(PLUS,SImode,$frame,$sym)
"""
    for name,addr,_ in ADDRS:
        for mode in MODES:
            for attr in ATTRS:
                width=9 if mode=='QI' else 18
                s+='set $m=gen_rtx_MEM(%smode,%s)\n'%(mode,addr)
                if attr!='noexpr':
                    meta='$int' if attr=='fullword' else '$f'+mode if attr=='field' else '$t'+mode
                    s+='call set_mem_expr($m,%s)\n'%meta
                if attr!='nooffset':
                    s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(1 if attr=='offset' else 0)
                s+='call set_mem_align($m,%d)\n'%(1 if attr=='unaligned' else width)
                s+='set $m->frame_related=1\nset $m->volatil=%d\n'%(attr=='volatile')
                s+='set $pat=gen_rtx_fmt_ee(SET,VOIDmode,$m,$r%s)\n'%mode
                s+=('printf "ROW %s %s %s %%d %%d %%d %%d %%d\\n",'
                    '$m->fld[1].rtmem->align,pdp10_scalar_mem_p($m),recog($pat,0,0),'
                    'pdp10_speed_cost_v6($pat,SET),pdp10_combine_pattern_ticks_v8($pat,1)\n')%(name,mode,attr)
    return s+'quit\n'


def probe(gdb,cc1,d,arch,opt,bits,audit):
    s=script(arch,opt,bits)
    src='int q(int a,int b) { return a/b; }\n'
    if not audit:
        d.mkdir()
        (d/'probe.c').write_text(src,encoding='ascii')
        (d/'probe.gdb').write_text(s,encoding='ascii')
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',d/'probe.gdb',cc1],cwd=d,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
    require((d/'probe.c').read_text()==src and (d/'probe.gdb').read_text()==s,'input drift')
    found=re.findall(r'^ROW (\w+) (\w+) (\w+) (\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$',(d/'gdb.log').read_text(),re.M)
    require([r[:3] for r in found]==[(n,m,a) for n,_,_ in ADDRS for m in MODES for a in ATTRS],'probe domain')
    return [dict(address=n,mode=m,attr=a,align=int(al),scalar=int(sc),recognition=int(r),speed_units=int(c),combine_ticks=int(t))
            for n,m,a,al,sc,r,c,t in found]


def timing():
    w=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    count=w['check_old']()+w['check_extended'](w['MANIFEST'])
    e=w['ea_model']; word=e.WORD; half=e.HALF
    prices={}
    checked=0
    for mode,op,base,delay in (('QI',0o202,5650,781),('HI',0o542,8216,480)):
        require(w['word_ticks'](op,2,0,0,[(0o1200,None,False)])==base,'direct')
        for name,_,y in ADDRS:
            if y is None:continue
            y &= half
            carry=0 if not y else 20*(36-((y&-y).bit_length()-1))-15
            bound=base+max(0,3150+645+carry+delay+50-4950)
            prices[name,mode]=bound
            for target in (0o20,0o100,0o1200,0o37777):
                for high in (0,word^half,0o400000000000,0o525252000000):
                    x=high|((target-y)&half)
                    require(w['word_ticks'](op,2,0,0,[(y,x,False)])<=bound,'EA envelope')
                    checked+=1
    return count,prices,checked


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
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-INDEX-STORE-PRICE-20261205-V179B.json').read_text())
    require(sha(old)==prior['driver_selection']['cc1'] and sha(new)==CC1 and sha(gdb)==oldprice['gdb_sha256'],'compiler/GDB identity')
    for k,h in oldprice['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    count,prices,checked=timing()
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    def cell(profile):
        arch,opt,bits=profile
        stem='%s-%s-%d'%profile
        before=probe(gdb,old,w/('old-'+stem),*profile,a.audit)
        after=probe(gdb,new,w/('new-'+stem),*profile,a.audit)
        changes=0
        for x,y in zip(before,after):
            require(x['align']==(1 if x['attr']=='unaligned' else 9 if x['mode']=='QI' else 18),'alignment control')
            if arch=='pdp6' and opt!='Os' and x['attr']=='normal' and (x['address'],x['mode']) in prices:
                t=prices[x['address'],x['mode']]
                require(x['recognition']>=0 and x['scalar']==1 and x['recognition']==y['recognition']
                        and x['combine_ticks']==-1
                        and y['combine_ticks']==t and y['speed_units']==(4*t+4350)//4351,
                        'positive price '+str((profile,x,y)))
                require(all(x[k]==y[k] for k in x if k not in ('speed_units','combine_ticks')),'recognition drift')
                changes+=1
            else:
                require(x==y,'unexpected change '+str((profile,x,y)))
        return dict(arch=arch,opt=opt,bits=bits,old=before,new=after,changes=changes,
                    script_sha256=sha(w/('new-'+stem)/'probe.gdb'))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(cell,profiles))
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-narrow-index-v180a',parent_sha256=sha(PARENT),
        source_sha256=sources,tools_sha256=oldprice['tools_sha256'],
        old_cc1_sha256=sha(old),cc1_sha256=sha(new),gdb_sha256=sha(gdb),
        word_price_samples=count,ea_checks=checked,rows=rows,
        reference_ticks={n+'-'+m:t for (n,m),t in prices.items()},
        probes=sum(len(r['new']) for r in rows),changed=sum(r['changes'] for r in rows),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report['probes'],'probes per compiler;',report['changed'],'corrected prices;',count,'word samples;',checked,'EA bounds')

if __name__=='__main__':main()
