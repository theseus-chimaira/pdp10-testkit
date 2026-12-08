#!/usr/bin/env python3
"""Bind new normalized forms to exact linked words and root offsets."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
F = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T = F['O'],F['T']
ANCHOR='f0bf4f51269a2d5d0f589229b5f6ee44bbdef928b4bb459b615ab3069798013c'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('form-report','form-work','guest-report','guest-work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    require(sha(a.form_report)==ANCHOR,'form report')
    r=load(a.form_report)
    m=load(ROOT/'manifests/PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json')
    require(sha(a.guest_report)==m['reports']['guest-v288.json'],'guest report')
    guests={v['cell']:v for v in load(a.guest_report)['rows']}
    wanted=Counter({tuple(k):n for k,n in r['new_form_instances']})
    require(len(wanted)==6,'form domain')
    start=O['object_data'](O['words'](a.form_work/'crt/root.dobj'))
    require(sha(a.form_work/'crt/root.dobj')==sha(a.guest_work/'crt.dobj'),'startup identity')
    start=len(start['text'])
    counts=Counter(); words=defaultdict(Counter); cells=[]
    for q in r['rows']:
        if q['status']!='FRESH_FORM_PASS':continue
        n=q['cell'];g=guests[n];d=a.form_work/n/'new'
        p=d/'root.dobj';t=d/'root.trace';im=a.guest_work/n/'guest.dxr'
        require(sha(p)==q['new_root']['object_sha256']==g['object_sha256'],'object identity')
        require(sha(t)==q['new_root']['trace_sha256'] and sha(im)==g['image_sha256'],'trace/image identity')
        o=O['object_data'](O['words'](p))
        k,rewrite=T['trace'](t,o['text']+o['data'])
        require(rewrite==q['new_root']['rewrites'],'rewrite identity')
        linked=O['words'](im)[3+start:3+start+len(o['text'])]
        require(len(linked)==len(o['text']),'root extent')
        rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        seen=Counter(); sites=[]
        for i,(word,kind) in enumerate(zip(linked,k)):
            if kind!='I':continue
            f=F['form'](word,i in rels,True)
            if f not in wanted:continue
            seen[f]+=1; words[f][word]+=1
            sites.append(dict(offset=i,pc='%06o'%(0o1000+start+i),word='%012o'%word,form=list(f)))
        delta=Counter({tuple(f):v for f,v in q['form_delta'] if tuple(f) in wanted})
        require(seen==delta,'per-cell new form population '+n)
        counts.update(seen)
        cells.append(dict(cell=n,object_sha256=sha(p),image_sha256=sha(im),sites=sites))
    require(len(cells)==80 and counts==wanted,'new form coverage')
    joins=[dict(form=list(f),instances=counts[f],words=[['%012o'%w,n] for w,n in sorted(words[f].items())]) for f in sorted(wanted)]
    result=dict(schema='gcc-pdp6-natural-form-words-v291',form_report_sha256=ANCHOR,
                cc1_sha256=r['cc1_sha256'],script_sha256=sha(__file__),joins=joins,cells=cells,
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',sum(counts.values()),'linked occurrences;',sum(len(x['words']) for x in joins),'distinct exact words')
    for j in joins:print(j)


if __name__=='__main__':main()
