#!/usr/bin/env python3
"""Bind specific moved call sites; preserve genuine producer deltas."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
NEW='c22aa9014643ae2fa24df41b531de5abd300f02cab6b1ae4819f2b4c23108e64'
REPORT='55bd48ecebe539387131614272f1bef3cc3bcc79cdfe764a2bb8971b64b9bf60'
DERIVED=((12633,13150),(10079,10111),(12489,13006),(12457,12974),(10397,10441))
SCALAR=(('recog_5',7588,'recog_6',8349),('recog_5',7117,'recog_6',7878),
        ('peephole2_1',17172,'peephole2_1',18558),
        ('peephole2_1',17114,'peephole2_1',18500))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-source','new-build','producer-report','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    g=M/'PDP6-GCC-MEMORY-EXTRACT-LENGTH-20261207-V287.json'
    require(sha(f)==OLD and sha(g)==NEW and sha(a.producer_report)==REPORT,'anchors')
    old=load(f);new=load(g);r=load(a.producer_report)
    require(r['counts']=={'PASS_TRACE':80} and r['scalar_cells']==56,'scope')
    require(sha(a.new_build/'cc1')==r['cc1_sha256']==new['cc1_sha256'],'compiler')
    src=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c'
    require(sha(a.old_source)==old['source_sha256']['pdp10-gcc/gcc/config/pdp10/pdp10.c'],'old source')
    require(sha(src)==new['source_delta']['pdp10.c']['new'],'new source')
    ob=Path(old['compiler_build'])
    require(sha(ob/'insn-recog.c')==old['generated']['insn-recog.c'],'old recognizer')
    # The v289 inventory replays the output generator.  For recognizer
    # identity bind the actual private build file and regenerate it.
    import subprocess
    md=src.with_suffix('.md')
    recog=a.new_build/'insn-recog.c'
    require(subprocess.check_output([a.new_build/'genrecog','pdp10.md'],cwd=md.parent,stderr=subprocess.DEVNULL)==recog.read_bytes(),'current recognizer')
    maps=[];dm={};sm={}
    def snippet(path,line,before,after):
        lines=path.read_text().split('\n')
        return '\n'.join(lines[line-1-before:line+after])
    for u,v in DERIVED:
        x=snippet(a.old_source,u,2,2);y=snippet(src,v,2,2)
        require(x==y and 'output_bitfield_move' in x,'derived call '+str(u))
        dm['pdp10.c:'+str(u)]='pdp10.c:'+str(v)
        maps.append(dict(file='pdp10.c',old=u,new=v,context=x))
    for fn,u,gn,v in SCALAR:
        # Match the entire condition and return/peephole continuation,
        # not the unrelated generated jump labels preceding it.
        width=2 if fn.startswith('recog_') else 3
        x=snippet(ob/'insn-recog.c',u,0 if fn.startswith('recog_') else 3,width)
        y=snippet(recog,v,0 if fn.startswith('recog_') else 3,width)
        require(x==y and 'pdp10_scalar_mem_p' in x,'scalar condition '+str(u))
        sm[fn,'insn-recog.c:'+str(u)]=(gn,'insn-recog.c:'+str(v))
        maps.append(dict(file='insn-recog.c',old=u,new=v,old_caller=fn,new_caller=gn,context=x))
    totals=Counter();cells=[]
    for row in r['rows']:
        counts={}
        for name in ('derived_delta','scalar_delta'):
            d=row[name]
            if d is None:continue
            u=Counter();v=Counter()
            for k,n in d['removed']:
                k=list(k)
                if name=='derived_delta':k[1]=dm.get(k[1],k[1])
                else:k[12],k[13]=sm.get(tuple(k[12:14]),tuple(k[12:14]))
                u[tuple(k)]+=n
            for k,n in d['added']:v[tuple(k)]+=n
            retired=u-v;added=v-u
            if name=='derived_delta':
                require(not retired and all(k[0]=='pdp10_output_insv' and k[2:6]==(1,0,18,18) and k[-1]==1 for k in added),'new producer domain')
            else:
                require(not added and all(k[12:14]==('gen_movhi','insn-emit.c:2042') and k[0]=='flag' and k[-1]==0 for k in retired),'retired observer domain')
            counts[name]=dict(removed=sum(retired.values()),added=sum(added.values()))
            totals[name,'removed']+=sum(retired.values());totals[name,'added']+=sum(added.values())
        if row['scalar_delta'] is not None:
            require(counts['derived_delta']['added']==counts['scalar_delta']['removed'],'per-cell field insert correlation')
        require(not row['split_delta']['removed'] and not row['split_delta']['added'],'split drift')
        cells.append(dict(cell=row['cell'],residual=counts,late_delta=row['late_delta']))
    require(totals['derived_delta','added']==totals['scalar_delta','removed']==88,'residual extent')
    report=dict(schema='gcc-pdp6-producer-sites-v289',parent_sha256=NEW,historical_sha256=OLD,
                producer_report_sha256=REPORT,cc1_sha256=r['cc1_sha256'],script_sha256=sha(__file__),
                source_sha256={'old':sha(a.old_source),'new':sha(src),'old_recog':sha(ob/'insn-recog.c'),'new_recog':sha(recog)},
                site_maps=maps,cells=cells,new_halfword_insert_observations=88,retired_movhi_predicate_observations=88,
                scope_cells=80,remaining_producer_cells=844,late_delta_review_pending=True,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 9 specific site mappings; 88 added halfword insert observations and 88 retired movhi predicate observations')


if __name__=='__main__':main()
