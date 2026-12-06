#!/usr/bin/env python3
"""Exercise the actual cc1 scalar classifiers with explicit RTL metadata.

Synthetic cases deliberately include conflicting and unproven metadata.
They characterize predicate boundaries, not legal C producer reachability.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-SCALAR-FIELDS-FINAL-20261205-V175A.json'
META=('none','char','short','int','pointer','field')
ADDR=('symbol','index','frame','stack','indirect')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def probes():
    for mode,addr,meta,flag in itertools.product(('QI','HI','SI'),ADDR,META,(0,1)):
        yield mode,addr,meta,flag,{'QI':9,'HI':18,'SI':9}[mode],0
    # Offset, alignment and provenance boundaries for destructive insertion.
    for addr,meta,flag,align,offset in itertools.product(
            ('symbol','frame'),('none','char','field'),(0,1),(9,36),(None,0,1)):
        yield 'SI',addr,meta,flag,align,offset


def script(arch,opt,bits):
    s="""set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=%s -%s -mlong-long-%dbit probe.c -o probe.s
disable 1
set $char=build_decl(VAR_DECL,0,integer_types[itk_char])
set $short=build_decl(VAR_DECL,0,integer_types[itk_short])
set $int=build_decl(VAR_DECL,0,integer_types[itk_int])
set $pointer=build_decl(VAR_DECL,0,build_pointer_type(integer_types[itk_char]))
set $field=build_decl(FIELD_DECL,0,integer_types[itk_char])
set $symbol=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $index=gen_rtx_REG(SImode,3)
set $frame=gen_rtx_REG(SImode,14)
set $stack=gen_rtx_REG(SImode,15)
set $indirect=gen_rtx_MEM(SImode,$frame)
"""%(arch,opt,bits)
    rows=list(dict.fromkeys(probes()))
    for i,(mode,addr,meta,flag,align,offset) in enumerate(rows):
        s+='set $m=gen_rtx_MEM(%smode,$%s)\n'%(mode,addr)
        if meta!='none':s+='call set_mem_expr($m,$%s)\n'%meta
        if offset is not None:s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%offset
        s+='call set_mem_align($m,%d)\nset $m->frame_related=%d\n'%(align,flag)
        s+=('printf "ROW %d %%d %%d\\n",pdp10_scalar_mem_p($m),'
            'pdp10_scalar_qi_word_slot_p($m)\n')%i
    return s+'quit\n',rows


def run_profile(cc1,d,arch,opt,bits,audit):
    s,cases=script(arch,opt,bits)
    if not audit:
        d.mkdir()
        (d/'probe.c').write_text('int q(int a,int b) { return a/b; }\n',encoding='ascii')
        (d/'probe.gdb').write_text(s,encoding='ascii')
        r=subprocess.run(['gdb','-nx','-batch','-x',str(d/'probe.gdb'),str(cc1)],
                         cwd=d,capture_output=True,text=True,timeout=120)
        (d/'gdb.log').write_text(r.stdout+r.stderr)
        require(r.returncode==0,'gdb failed '+str(d))
    require((d/'probe.gdb').read_text()==s,'probe source drift')
    found=re.findall(r'^ROW (\d+) ([01]) ([01])$',(d/'gdb.log').read_text(),re.M)
    require(len(found)==len(cases),'missing probes')
    rows=[]
    for i,((mode,addr,meta,flag,align,offset),(idx,general,narrow)) in enumerate(zip(cases,found)):
        require(i==int(idx),'probe order')
        general,narrow=int(general),int(narrow)
        # Destructive replacement is allowed only with a known narrow
        # declaration and no offset. A nested MEM/pointer is never proof.
        necessary=(mode=='SI' and meta=='char' and offset==0 and
                   addr!='indirect' and general==1)
        require(bool(narrow)==necessary,'destructive slot proof '+str(cases[i]))
        if addr=='indirect' or meta=='pointer':
            require(general==0,'pointer exclusion')
        if addr in ('frame','stack') and not flag and meta=='none' and mode!='SI':
            require(general==0,'anonymous narrow frame exclusion')
        category=('narrow-slot' if narrow else 'general-only' if general else 'rejected')
        rows.append(dict(mode=mode,address=addr,metadata=meta,scalar_flag=flag,
                         alignment=align,offset=offset,general=general,narrow=narrow,
                         category=category))
    return dict(arch=arch,opt=opt,bits=bits,rows=rows,script_sha256=sha(d/'probe.gdb'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==prior['driver_selection']['cc1'],'cc1 drift')
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(lambda x:run_profile(cc1,w/('%s-%s-%d'%x),*x,a.audit),profiles))
    require(all(x['rows']==rows[0]['rows'] for x in rows),'profile-dependent classifier')
    sources=dict(prior['source_sha256'])
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    report=dict(schema='gcc-pdp6-scalar-metadata-v176a',parent_sha256=sha(PARENT),
                source_sha256=sources,cc1_sha256=sha(cc1),rows=rows,
                probes=sum(len(x['rows']) for x in rows),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(profiles),'profiles;',report['probes'],'probes;',len(rows[0]['rows']),'distinct metadata shapes')
    from collections import Counter
    print(Counter(r['category'] for r in rows[0]['rows']))

if __name__=='__main__':main()
