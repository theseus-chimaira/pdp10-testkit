#!/usr/bin/env python3
"""Check bounded HRRZM EA prices against independent ordinary timing."""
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
PARENT=ROOT/'manifests/PDP6-GCC-FIELD-PRICE-FINAL-20261205-V178A.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='91ae54c99d52048499cda2edb09f4479c5ad5217d1319abbfe9419cb963f9c91'
CC1='f05ea07ced6014e414aa2e97b3562ebdeb3bacbd98c649817dd930e6841b98b6'
# Address shapes: expressions are literal RTL construction, not C reachability.
ADDRS=(
    ('symbol','$sym',8216),
    ('reg','$idx',8216),
    ('ac0','$zero',8216),
    ('plus1','$p1',8296),
    ('plus2','$p2',8276),
    ('plus4','$p4',8256),
    ('plus8','$p8',8236),
    ('plus16','$p16',8216),
    ('minus1','$pm1',8296),
    ('indreg','$ind',12916),
    ('indplus','$indplus',12916),
    ('symbolindex','$psym',None),
    ('absolute','gen_rtx_CONST_INT(VOIDmode,1024)',None),
    ('tiny','gen_rtx_CONST_INT(VOIDmode,3)',None),
)
FORMS=('zero','sign','word')
ATTRS=('normal','volatile','unaligned')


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
set $r=gen_rtx_REG(HImode,2)
set $w=gen_rtx_REG(SImode,2)
set $z=gen_rtx_fmt_e(ZERO_EXTEND,SImode,$r)
set $s=gen_rtx_fmt_e(SIGN_EXTEND,SImode,$r)
set $idx=gen_rtx_REG(SImode,3)
set $zero=gen_rtx_REG(SImode,0)
set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
"""%(arch,opt,bits)
    for name,y in (('p1',1),('p2',2),('p4',4),('p8',8),('p16',16),('pm1',-1)):
        s+='set $%s=gen_rtx_fmt_ee(PLUS,SImode,$idx,gen_rtx_CONST_INT(VOIDmode,%d))\n'%(name,y)
    s+="""set $ind=gen_rtx_MEM(SImode,$idx)
set $indplus=gen_rtx_MEM(SImode,$p1)
set $psym=gen_rtx_fmt_ee(PLUS,SImode,$idx,$sym)
"""
    for name,addr,_ in ADDRS:
        for attr in ATTRS:
            s+='set $m=gen_rtx_MEM(SImode,%s)\n'%addr
            if attr=='unaligned':
                # Force actual MEM attributes: bare default nine-bit
                # alignment is canonicalized away by get_mem_attrs.
                s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,0))\n'
            s+='call set_mem_align($m,%d)\n'%(9 if attr=='unaligned' else 36)
            if attr=='unaligned':
                s+='printf "ALIGN %s %%d\\n",$m->fld[1].rtmem->align\n'%name
            s+='set $m->volatil=%d\n'%(attr=='volatile')
            for form,r in zip(FORMS,('$z','$s','$w')):
                s+='set $pat=gen_rtx_fmt_ee(SET,VOIDmode,$m,%s)\n'%r
                s+=('printf "ROW %s %s %s %%d %%d %%d\\n",recog($pat,0,0),'
                    'pdp10_speed_cost_v6($pat,SET),pdp10_combine_pattern_ticks_v8($pat,1)\n')%(name,attr,form)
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
    require(re.findall(r'^ALIGN (\w+) (\d+)$',(d/'gdb.log').read_text(),re.M)==
            [(n,'9') for n,_,_ in ADDRS],'explicit unaligned control')
    found=re.findall(r'^ROW (\w+) (\w+) (\w+) (-?\d+) (-?\d+) (-?\d+)$',(d/'gdb.log').read_text(),re.M)
    require([r[:3] for r in found]==[(n,a,f) for n,_,_ in ADDRS for a in ATTRS for f in FORMS],'probe domain')
    return [dict(address=n,attr=a,form=f,recognition=int(r),speed_units=int(c),combine_ticks=int(t))
            for n,a,f,r,c,t in found]


def timing():
    # Check independent sampled word model, then construct the
    # conservative schedule envelope using maximum known-Y carry.
    w=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    count=w['check_old']()+w['check_extended'](w['MANIFEST'])
    e=w['ea_model']; word=e.WORD; half=e.HALF
    base=w['word_ticks'](0o552,2,0,0,[(0o1200,None,False)])
    require(base==8216,'direct price')
    # A carry may propagate beyond the 18-bit address field. Some
    # longest carries resolve to fast ACs; price an upper envelope
    # for the core-target domain rather than claiming exactness.
    def bound(y):
        y &= half
        carry=0 if not y else 20*(36-((y&-y).bit_length()-1))-15
        return base+max(0,3150+645+carry+480+50-4950)
    require([bound(y) for y in (1,2,4,8,16,-1)]==[8296,8276,8256,8236,8216,8296],'carry envelope')
    witnesses=[]
    for n,steps,upper in (
        ('direct',[(0o1200,None,False)],8216),
        ('reg',[(0,0o1200,False)],8216),
        ('ac0',[(0,None,True),(0o1200,None,False)],8216),
        ('core-indirect',[(0,0o2000,True),(0o1200,None,False)],12916),
        ('core-indirect-indexed',[(1,0o1777,True),(0o1200,None,False)],12916)):
        got=w['word_ticks'](0o552,2,0,0,steps)
        require(got==upper,'witness '+n)
        witnesses.append((n,got))
    checked=0
    for y in (0,1,2,4,8,16,half):
        for target in (0o20,0o100,0o1200,0o37777):
            for high in (0,word^half,0o400000000000,0o525252000000):
                x=high|((target-y)&half)
                got=w['word_ticks'](0o552,2,0,0,[(y,x,False)])
                require(got<=bound(y),'indexed envelope')
                got=w['word_ticks'](0o552,2,0,0,[(y,x,True),(0o1200,None,False)])
                require(got==12916,'indirect envelope')
                checked+=2
    return count,witnesses,checked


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
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-FIELD-PRICE-20261205-V178A.json').read_text())
    require(sha(old)==prior['driver_selection']['cc1'] and sha(new)==CC1 and sha(gdb)==oldprice['gdb_sha256'],'compiler/GDB identity')
    for k,h in oldprice['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    count,witnesses,checked=timing()
    prices={n:t for n,_,t in ADDRS if t is not None and n!='symbol'}
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    def cell(profile):
        arch,opt,bits=profile
        stem='%s-%s-%d'%profile
        before=probe(gdb,old,w/('old-'+stem),*profile,a.audit)
        after=probe(gdb,new,w/('new-'+stem),*profile,a.audit)
        changes=0
        for x,y in zip(before,after):
            if arch=='pdp6' and opt!='Os' and x['attr']=='normal' and x['form']=='zero' and x['address'] in prices:
                t=prices[x['address']]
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
              ROOT/'tools/derive-pdp6-ea-price-v1.py',ROOT/'tools/derive-pdp6-transfer-price-v1.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-index-store-v179b',parent_sha256=sha(PARENT),
        source_sha256=sources,tools_sha256=oldprice['tools_sha256'],
        old_cc1_sha256=sha(old),cc1_sha256=sha(new),gdb_sha256=sha(gdb),
        word_price_samples=count,ea_witnesses=witnesses,ea_checks=checked,rows=rows,
        probes=sum(len(r['new']) for r in rows),changed=sum(r['changes'] for r in rows),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(report['probes'],'probes per compiler;',report['changed'],'corrected prices;',count,'word samples;',checked,'EA bounds')

if __name__=='__main__':main()
