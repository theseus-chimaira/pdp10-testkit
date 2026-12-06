#!/usr/bin/env python3
"""Compare bounded symbolic-index store costs in the actual compilers.

The relocated Y is unknown. Use a conservative core-target envelope,
not an assertion that the longest carry reaches core memory.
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
PARENT=ROOT/'manifests/PDP6-GCC-FIELD-INDEX-FINAL-20261205-V181A.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='319392640467493bc25170922d0f74bc6102fc32d71fa750bba728ae4a9571c8'
CC1='5d2b78411090c6703b6e4f31ed7baeaacbf646429afe24613a49a23648d06d8a'
SHAPES=(
    ('symbol','symidx','normal'),('plus1','plus1','normal'),
    ('minus1','minus1','normal'),('plusmax','plusmax','normal'),
    ('minusmax','minusmax','normal'),
    ('encoded','encoded','normal'),('absolute','absidx','normal'),
    ('indirect','ind','normal'),('direct','sym','normal'),
    ('register','frame','normal'),('volatile','symidx','volatile'),
    ('unaligned','symidx','unaligned'),('missing','symidx','missing'),
    ('offset','symidx','offset'),('unflagged','symidx','unflagged'),
)
FORMS=('qi','hi','zero','masked','subqi','subhi')
POSITIVE={'symbol','plus1','minus1','plusmax','minusmax'}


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
set $tQI=build_decl(VAR_DECL,0,integer_types[itk_char])
set $tHI=build_decl(VAR_DECL,0,integer_types[itk_short])
set $tSI=build_decl(VAR_DECL,0,integer_types[itk_int])
set $rQI=gen_rtx_REG(QImode,2)
set $rHI=gen_rtx_REG(HImode,2)
set $rSI=gen_rtx_REG(SImode,2)
set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $frame=gen_rtx_REG(SImode,14)
set $symidx=gen_rtx_fmt_ee(PLUS,SImode,$frame,$sym)
set $absidx=gen_rtx_fmt_ee(PLUS,SImode,$frame,gen_rtx_CONST_INT(VOIDmode,262144))
set $ind=gen_rtx_MEM(SImode,$symidx)
set $z=gen_rtx_fmt_e(ZERO_EXTEND,SImode,$rHI)
set $a=gen_rtx_fmt_ee(AND,SImode,$rSI,gen_rtx_CONST_INT(VOIDmode,511))
"""%(arch,opt,bits)
    for n,y in (('plus1',1),('minus1',-1),('plusmax',262143),
                ('minusmax',-262143),('encoded',0o11000000000)):
        s+='set $y=gen_rtx_fmt_e(CONST,SImode,gen_rtx_fmt_ee(PLUS,SImode,$sym,gen_rtx_CONST_INT(VOIDmode,%d)))\n'%y
        s+='set $%s=gen_rtx_fmt_ee(PLUS,SImode,$frame,$y)\n'%n
    for name,addr,attr in SHAPES:
        for form in FORMS:
            mode={'qi':'QI','hi':'HI'}.get(form,'SI')
            width={'QI':9,'HI':18,'SI':36}[mode]
            align=1 if attr=='unaligned' else width
            s+='set $m=gen_rtx_MEM(%smode,$%s)\n'%(mode,addr)
            if attr!='missing':
                s+='call set_mem_expr($m,$t%s)\n'%mode
            s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(attr=='offset')
            s+='call set_mem_align($m,%d)\n'%align
            s+='set $m->frame_related=%d\nset $m->volatil=%d\n'%(attr!='unflagged',attr=='volatile')
            dest='$m';src='$r'+mode
            if form=='zero':src='$z'
            elif form in ('masked','subqi','subhi'):
                n=18 if form=='subhi' else 9
                s+='set $f=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))\n'%(n,36-n)
                dest='$f';src='$a'
                if form=='subqi':dest='gen_rtx_SUBREG(QImode,$f,3)';src='$rQI'
                elif form=='subhi':dest='gen_rtx_SUBREG(HImode,$f,2)';src='$rHI'
            s+='set $pat=gen_rtx_fmt_ee(SET,VOIDmode,%s,%s)\n'%(dest,src)
            s+=('printf "ROW %s %s %%d %%d %%d %%d\\n",$m->fld[1].rtmem->align,'
                'recog($pat,0,0),pdp10_speed_cost_v6($pat,SET),'
                'pdp10_combine_pattern_ticks_v8($pat,1)\n')%(name,form)
    return s+'quit\n'


def probe(gdb,cc1,d,profile,audit):
    s=script(*profile)
    source='int q(int a,int b) { return a/b; }\n'
    if not audit:
        d.mkdir()
        (d/'probe.c').write_text(source,encoding='ascii')
        (d/'probe.gdb').write_text(s,encoding='ascii')
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',d/'probe.gdb',cc1],
                cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
    require((d/'probe.c').read_text()==source and (d/'probe.gdb').read_text()==s,'probe input')
    found=re.findall(r'^ROW (\w+) (\w+) (\d+) (-?\d+) (-?\d+) (-?\d+)$',(d/'gdb.log').read_text(),re.M)
    require([r[:2] for r in found]==[(n,f) for n,_,_ in SHAPES for f in FORMS],'probe domain')
    return [dict(shape=n,form=f,align=int(a),recognition=int(r),speed_units=int(c),combine_ticks=int(t))
            for n,f,a,r,c,t in found]


def timing():
    w=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    b=runpy.run_path(str(ROOT/'tools/derive-pdp6-byte-price-v1.py'))
    count=w['check_old']()+w['check_extended'](w['MANIFEST'])
    model=list(b['derive']())
    row=next(r for r in model if tuple(r[:6])==('137','core','core',0,1,0))
    dpb=max(int(row[6])+75*8,int(row[7]))+705
    prices={'masked':dpb,'subqi':dpb}
    checks=0
    e=w['ea_model'];half=e.HALF;whole=e.WORD
    for form,op,base,delay in (('qi',0o202,5650,781),('hi',0o542,8216,480),('zero',0o552,8216,480)):
        require(w['word_ticks'](op,2,0,0,[(0o1200,None,False)])==base,'direct')
        bound=base+max(0,3150+645+705+delay+50-4950)
        prices[form]=bound
        for y in (0,1,2,4,0o177777,0o400000,half):
            for target in (0o20,0o100,0o1200,0o37777):
                for high in (0,whole^half,0o400000000000,0o525252000000):
                    x=high|((target-y)&half)
                    require(w['word_ticks'](op,2,0,0,[(y,x,False)])<=bound,'EA bound')
                    checks+=1
    prices['subhi']=prices['hi']
    require(prices=={'masked':14578,'subqi':14578,'qi':6031,'hi':8296,'zero':8296,'subhi':8296},'reference')
    return count,len(model),prices,checks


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
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-FIELD-INDEX-PRICE-20261205-V181A.json').read_text())
    require(sha(old)==prior['driver_selection']['cc1'] and sha(new)==CC1 and sha(gdb)==oldprice['gdb_sha256'],'compiler/GDB identity')
    for k,h in oldprice['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    count,components,prices,checks=timing()
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    def cell(profile):
        arch,opt,bits=profile
        stem='%s-%s-%d'%profile
        before=probe(gdb,old,w/('old-'+stem),profile,a.audit)
        after=probe(gdb,new,w/('new-'+stem),profile,a.audit)
        changes=0
        for x,y in zip(before,after):
            align=1 if x['shape']=='unaligned' else {'qi':9,'hi':18}.get(x['form'],36)
            require(x['align']==y['align']==align,'alignment control')
            active=arch=='pdp6' and opt!='Os'
            positive=(x['shape'] in POSITIVE or
                      (x['shape'] in ('missing','offset','unflagged') and x['form']=='zero') or
                      # The existing narrow frame fallback accepts a
                      # real narrow declaration even without the flag.
                      (x['shape']=='unflagged' and x['form'] in ('qi','hi')))
            if active and positive:
                t=prices[x['form']]
                require(x['recognition']>=0 and x['recognition']==y['recognition']
                        and x['combine_ticks']==-1
                        and y['combine_ticks']==t and y['speed_units']==(4*t+4350)//4351,
                        'positive price '+str((profile,x,y)))
                changes+=1
            else:require(x==y,'unexpected change '+str((profile,x,y)))
        return dict(arch=arch,opt=opt,bits=bits,old=before,new=after,changes=changes,
                    script_sha256=sha(w/('new-'+stem)/'probe.gdb'))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(cell,profiles))
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-symbol-index-v182b',parent_sha256=sha(PARENT),
        source_sha256=sources,tools_sha256=oldprice['tools_sha256'],
        old_cc1_sha256=sha(old),cc1_sha256=sha(new),gdb_sha256=sha(gdb),
        word_price_samples=count,byte_model_components=components,ea_checks=checks,
        reference_ticks=prices,rows=rows,probes=sum(len(r['new']) for r in rows),
        changed=sum(r['changes'] for r in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report['probes'],'probes per compiler;',report['changed'],'corrected prices;',count,'word samples;',checks,'EA bounds')

if __name__=='__main__':main()
