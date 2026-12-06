#!/usr/bin/env python3
"""Qualify the legality boundary of indirect explicit-field costs."""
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
PARENT=ROOT/'manifests/PDP6-GCC-REBUILD-FIELD-FINAL-20261205-V183A.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='f4a8f3aa91c38121c865f97b8865de47f3c1680f26ae0e01ad392f0ff2858fc4'
CC1='5e727b0e79e0cc7caf58304714e60775874276627ccc9240864d388d481503c7'
ADDRS=('reg','plus1','symbolindex','direct','absolute','offset0','offset1','offsetminus1')
ATTRS=('anonymous','fullword','volatile')
FIELDS=((9,27),(18,18),(16,20),(9,0),(36,0))
OPS=('store','load','signed')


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
set $r=gen_rtx_REG(SImode,2)
set $reg=gen_rtx_REG(SImode,3)
set $direct=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $symbolindex=gen_rtx_fmt_ee(PLUS,SImode,$reg,$direct)
set $absolute=gen_rtx_CONST_INT(VOIDmode,1024)
set $int=build_decl(VAR_DECL,0,integer_types[itk_int])
set $char=build_decl(VAR_DECL,0,integer_types[itk_char])
"""%(arch,opt,bits)
    for name,y in (('plus1',1),('plus2',2),('plus16',16)):
        s+='set $%s=gen_rtx_fmt_ee(PLUS,SImode,$reg,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(name,y)
    for addr,attr in itertools.product(ADDRS,ATTRS):
        s+='set $ptr=gen_rtx_MEM(SImode,$%s)\n'%('reg' if addr.startswith('offset') else addr)
        s+='set $ptr->volatil=%d\n'%(attr=='pointervolatile')
        s+='set $ea=$ptr\n'
        if addr.startswith('offset'):
            y={'offset0':0,'offset1':1,'offsetminus1':-1}[addr]
            s+='set $ea=gen_rtx_fmt_ee(PLUS,SImode,$ptr,gen_rtx_CONST_INT(VOIDmode,%d))\n'%y
        s+='set $m=gen_rtx_MEM(SImode,$ea)\n'
        if attr in ('fullword','offset','narrow'):
            s+='call set_mem_expr($m,$%s)\n'%('char' if attr=='narrow' else 'int')
        s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(attr=='offset')
        s+='call set_mem_align($m,%d)\n'%(9 if attr=='unaligned' else 36)
        s+='set $m->frame_related=%d\nset $m->volatil=%d\n'%(attr in ('fullword','offset','narrow'),attr=='volatile')
        for n,pos in FIELDS:
            for op in OPS:
                code='SIGN_EXTRACT' if op=='signed' else 'ZERO_EXTRACT'
                s+='set $f=gen_rtx_fmt_eee(%s,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))\n'%(code,n,pos)
                dest,src=('$f','$r') if op=='store' else ('$r','$f')
                s+='set $pat=gen_rtx_fmt_ee(SET,VOIDmode,%s,%s)\n'%(dest,src)
                s+=('printf "ROW %s %s %d %d %s %%d %%d %%d %%d %%d %%d\\n",'
                    '$m->fld[1].rtmem->align,pdp10_legitimate_address_p(SImode,$ea,0),'
                    'pdp10_legitimate_address_p(SImode,$ea,1),recog($pat,0,0),'
                    'pdp10_speed_cost_v6(%s,SET),pdp10_combine_pattern_ticks_v8($pat,%d)\n')%(
                        addr,attr,n,pos,op,'$pat' if op=='store' else '$f',op=='store')
    return s+'quit\n'


def probe(gdb,cc1,d,profile,audit):
    s=script(*profile)
    src='int q(int a,int b) { return a/b; }\n'
    if not audit:
        d.mkdir()
        (d/'probe.c').write_text(src,encoding='ascii')
        (d/'probe.gdb').write_text(s,encoding='ascii')
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',d/'probe.gdb',cc1],cwd=d,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    require((d/'probe.c').read_text()==src and (d/'probe.gdb').read_text()==s,'probe input')
    found=re.findall(r'^ROW (\w+) (\w+) (\d+) (\d+) (\w+) (\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$',(d/'gdb.log').read_text(),re.M)
    rows=[dict(address=a,attr=b,width=int(n),pos=int(p),op=o,align=int(al),
               legal=int(l),strict=int(st),recognition=int(r),speed_units=int(c),combine_ticks=int(t))
          for a,b,n,p,o,al,l,st,r,c,t in found]
    require([(r['address'],r['attr'],r['width'],r['pos'],r['op']) for r in rows]==
            [(a,b,n,p,o) for a,b,(n,p),o in itertools.product(ADDRS,ATTRS,FIELDS,OPS)],'probe domain')
    return rows


def timing():
    w=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    b=runpy.run_path(str(ROOT/'tools/derive-pdp6-byte-price-v1.py'))
    count=w['check_old']()+w['check_extended'](w['MANIFEST'])
    model=list(b['derive']())
    rows={r[0]:(int(r[6]),int(r[7])) for r in model
          if tuple(r[1:6])==('ac','core',0,0,0)}
    require(w['word_ticks'](0o550,0,0,0,[(0o1200,None,False)])==8471,'HRRZ direct')
    require(w['word_ticks'](0o661,0,0,0,[(0o1100,None,False)])==5150,'TLO direct')
    e=w['ea_model'];half=e.HALF;whole=e.WORD
    bounds={}
    checks=0
    for name,ys in (('reg',(0,)),('plus1',(1,)),('plus2',(2,)),
                    ('plus16',(16,)),('symbolindex',(0,1,2,4,0o177777,0o400000,half))):
        bound=0
        for y in ys:
            carry=0 if not y else 20*(36-((y&-y).bit_length()-1))-15
            bound=max(bound,max(0,3150+645+carry+480+50-4950))
            for target in (0o20,0o100,0o1200,0o37777):
                for high in (0,whole^half,0o400000000000,0o525252000000):
                    x=high|((target-y)&half)
                    require(w['word_ticks'](0o550,0,0,0,[(y,x,False)])<=8471+bound,'EA bound')
                    checks+=1
        bounds[name]=bound
    require(bounds=={'reg':0,'plus1':80,'plus2':60,'plus16':0,'symbolindex':80},'EA envelope')
    return count,len(model),rows,bounds,checks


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
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-REBUILD-FIELD-PRICE-20261205-V183A.json').read_text())
    require(sha(old)==prior['driver_selection']['cc1'] and sha(new)==CC1 and sha(gdb)==oldprice['gdb_sha256'],'compiler/GDB identity')
    for k,h in oldprice['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    count,components,byte,bounds,checks=timing()
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    def cell(profile):
        arch,opt,bits=profile
        stem='%s-%s-%d'%profile
        before=probe(gdb,old,w/('old-'+stem),profile,a.audit)
        after=probe(gdb,new,w/('new-'+stem),profile,a.audit)
        changes=0
        for x,y in zip(before,after):
            require(x['align']==y['align']==(9 if x['attr']=='unaligned' else 36),'alignment')
            require(all(x[k]==y[k] for k in x if k not in ('speed_units','combine_ticks')),'recognition drift')
            addr,attr,n,pos,op=(x[k] for k in ('address','attr','width','pos','op'))
            legal=addr in ('reg','plus1','symbolindex')
            require(x['legal']==x['strict']==int(legal),'address legality '+str(x))
            if not legal:require(x['recognition']<0,'invalid address recognized '+str(x))
            active=arch=='pdp6' and opt!='Os'
            removed=(active and addr=='direct' and attr=='anonymous' and
                     ((op=='store' and n in (9,18,16)) or
                      (op=='load' and n in (9,18))) and pos!=0)
            if removed:
                require(x['combine_ticks']>0 and x['speed_units']>0 and
                        y['combine_ticks']==y['speed_units']==-1,
                        'invalid price removal '+str((profile,x,y)))
            else:
                require(x==y,'unexpected change '+str((profile,x,y)))
            if active and addr.startswith('offset'):
                require(y['combine_ticks']==y['speed_units']==-1,'offset unexpectedly priced')
            changes+=x!=y
        return dict(arch=arch,opt=opt,bits=bits,old=before,new=after,changes=changes,
                    script_sha256=sha(w/('new-'+stem)/'probe.gdb'))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(cell,profiles))
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-selector-price-v185a',parent_sha256=sha(PARENT),
        source_sha256=sources,tools_sha256=oldprice['tools_sha256'],
        old_cc1_sha256=sha(old),cc1_sha256=sha(new),gdb_sha256=sha(gdb),
        word_price_samples=count,byte_model_components=components,ea_checks=checks,
        reference_ea_ticks=bounds,rows=rows,probes=sum(len(r['new']) for r in rows),
        changed=sum(r['changes'] for r in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report['probes'],'probes per compiler;',report['changed'],'removed invalid prices;',count,'word samples;',checks,'EA bounds')

if __name__=='__main__':main()
