#!/usr/bin/env python3
"""Compare recognition and cost admission of raw vs split word stores."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-PACKED-ELEMENT-FINAL-20261206-V204C.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-transactions-v202.py'))
sha,require=V['sha'],V['require']
POSITIONS=(0,9,18,27)
SOURCE='\n'.join(
    'struct layout_%d { %sunsigned long word __attribute__((packed)); unsigned after:9; } __attribute__((packed));\nstruct layout_%d layout_%d;' %
    (p,'unsigned before:%d; '%p if p else '',p,p) for p in POSITIONS
)+'\nint q(int a,int b) { return a/b; }\n'


def script(profile):
    arch,opt,bits=profile
    s='''set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=%s -%s -mlong-long-%dbit probe.c -o probe.s
disable 1
set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $idx=gen_rtx_REG(SImode,3)
set $r=gen_rtx_REG(SImode,2)
'''%(arch,opt,bits)
    for p in POSITIONS:
        s+='set $decl=lookup_name(get_identifier("layout_%d"))\n'%p
        s+='set $field=$decl->common.type->type.values%s\n'%('->common.chain' if p else '')
        s+='set $ref=build(COMPONENT_REF,$field->common.type,$decl,$field)\n'
        for addr in ('sym','idx'):
            for meta in ('plain','packed','slice'):
                s+='set $m=gen_rtx_MEM(SImode,$%s)\n'%addr
                if meta=='packed':
                    s+='call set_mem_expr($m,$ref)\n'
                s+='call set_mem_align($m,36)\n'
                dest='$m'
                if meta=='slice':
                    width=36-p if p else 18
                    pos=p if p else 18
                    s+='set $f=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%d),gen_rtx_CONST_INT(VOIDmode,%d))\n'%(width,pos)
                    dest='$f'
                s+='set $s=gen_rtx_fmt_ee(SET,VOIDmode,%s,$r)\n'%dest
                s+=('printf "ROW %d %s %s %%d %%d %%d %%d\\n",'
                    'pdp10_packed_word_store_position($m),recog($s,0,0),'
                    'pdp10_speed_cost_v6($s,SET),pdp10_combine_pattern_ticks_v8($s,1)\n')%(p,addr,meta)
    return s+'quit\n'


def probe(gdb,cc,d,profile):
    d.mkdir()
    (d/'probe.c').write_text(SOURCE,encoding='ascii')
    (d/'probe.gdb').write_text(script(profile),encoding='ascii')
    with (d/'gdb.log').open('wb') as log:
        subprocess.run([gdb,'-nx','-batch','-x',d/'probe.gdb',cc],cwd=d,
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
    found=re.findall(r'^ROW (\d+) (\w+) (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$',
                     (d/'gdb.log').read_text(),re.M)
    require([(int(p),a,m) for p,a,m,*_ in found]==[
        (p,a,m) for p in POSITIONS for a in ('sym','idx') for m in ('plain','packed','slice')],
        'probe domain')
    return [dict(pos=int(p),address=a,metadata=m,packed_position=int(v),
                 recognition=int(r),speed_units=int(c),combine_ticks=int(t))
            for p,a,m,v,r,c,t in found]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','semantic','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    sem=json.loads(a.semantic.read_text())
    require(sem['parent_sha256']==sha(PARENT),'parent identity')
    for n,h in sem['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'source drift '+n)
    rel='lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    old,new=a.old_prefix/rel,a.prefix/rel
    require(sha(old)==sem['cc1_sha256']['old']==prior['driver_selection']['cc1']
            and sha(new)==sem['cc1_sha256']['candidate'],'cc1 identity')
    gdb=Path(shutil.which('gdb')).resolve()
    a.work.mkdir()
    profiles=[(arch,opt,bits) for arch in ('base','pdp6')
              for opt in ('O0','O2','Os') for bits in (71,72)]
    def task(profile):
        name='%s-%s-%d'%profile
        before=probe(gdb,old,a.work/('old-'+name),profile)
        after=probe(gdb,new,a.work/('new-'+name),profile)
        changes=0
        for x,y in zip(before,after):
            crossing=x['metadata']=='packed' and x['pos']!=0
            active=profile[0]=='pdp6' and profile[1]!='Os'
            require(x['packed_position']==(x['pos'] if crossing else 0),'metadata position')
            if crossing:
                require(x['recognition']==y['recognition']==-1,'raw crossing recognition')
            else:
                require(x['recognition']>=0,'control recognition')
            if crossing and active:
                require(x['speed_units']>=0 and x['combine_ticks']>=0
                        and y['speed_units']==y['combine_ticks']==-1,'crossing admission')
                plain=next(r for r in before if r['metadata']=='plain'
                           and r['pos']==x['pos'] and r['address']==x['address'])
                # The modeled EA schedule can overlap an indexed write.
                # Compare against the actual ordinary MOVEM control.
                require(x['combine_ticks']==plain['combine_ticks']==5650
                        and x['speed_units']==plain['speed_units']==6,
                        'old MOVEM price')
                changes+=1
            else:
                require(x==y,'unrelated price or recognition change')
        return dict(profile=profile,old=before,new=after,changed=changes,
                    script_sha256=sha(a.work/('new-'+name)/'probe.gdb'),
                    old_log_sha256=sha(a.work/('old-'+name)/'gdb.log'),
                    new_log_sha256=sha(a.work/('new-'+name)/'gdb.log'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(task,profiles))
    require(sum(r['changed'] for r in rows)==24,'change count')
    report=dict(schema='gcc-pdp6-packed-store-price-v205a',parent_sha256=sha(PARENT),
                semantic_sha256=sha(a.semantic),script_sha256=sha(Path(__file__)),
                cc1_sha256=sem['cc1_sha256'],gdb_sha256=sha(gdb),
                rows=rows,probes=288,changed=24,source_complete=False,
                deployment_ready=False,natural_producer_claim=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 288 recognition/price records per compiler; 24 corrected admissions')


if __name__=='__main__':
    main()
