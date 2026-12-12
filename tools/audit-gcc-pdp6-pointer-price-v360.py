#!/usr/bin/env python3
"""Join the three additional v358 halfword instructions to existing prices."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-delta-price-v356.py'))
S=R['S'];require=R['require'];sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
PARENT='5289d020751b7daf60feab22db1b724cc5e970d96a24c10af0309054ce18e114'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();m=M/'PDP6-GCC-PHASE-G-NATURAL-DELTA-20261208-V358.json';require(sha(m)==PARENT,'parent');r=json.loads(m.read_text());prior=Path.home()/'tmp/gcc-phase-g-linked-v347.mgfqYRCJ/price-r2.json';require(sha(prior)==R['PRICE'],'oracle report');old=json.loads(prior.read_text());exe=prior.parent/'price-r2/word/probe';require(sha(exe)==old['results']['word']['probe_sha256'],'probe identity')
    def bind():
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'install '+k)
        for k,h in r['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool '+k)
        for k,h in old['source_sha256'].items():require(sha(ROOT.parent/k)==h,'source '+k)
        for k,h in old['oracle_anchors'].items():require(sha(M/k)==h,'oracle anchor '+k)
    bind();model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));expected={};joins=[];vec=w/'vectors.tsv';data=w/'samples.tsv';repeat=w/'repeat.tsv';log=w/'probe.log'
    with vec.open('x') as out:
        for row in r['additional_form_keys']:
            op=int(row['form'][0],8);ac,ind,x=row['form'][1:4];require(op in (0o505,0o546) and not ind and not x,'form domain')
            for encoded,n in row['words']:
                word=int(encoded,8);y=word&0o777777;require(word==(op<<27)|(ac<<23)|y,'exact word');first=len(expected)
                for av in S['VALUES']:
                    for bv in (y,) if S['immediate'](op) else S['VALUES']:
                        k=len(expected);out.write('%d %03o %d 0 0 %06o %06o 0 %012o %012o 0\n'%(k,op,ac,y,y,av,bv));expected[k]=(op,0,model['word_ticks'](op,ac,av,bv,[(y,None,False)]))
                joins.append(dict(form=row['form'],word=encoded,instances=n,first=first,last=len(expected)-1))
    require(len(joins)==3 and len(expected)==253 and sum(x['instances'] for x in joins)==20,'extent')
    for f in (data,repeat):
        with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(data)==sha(repeat),'repeat');rows=list(csv.DictReader(data.open(),delimiter='\t'));S['compare'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:S['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    bind();r=dict(schema='gcc-pdp6-pointer-price-v360',parent_sha256=PARENT,script_sha256=sha(__file__),source_sha256=old['source_sha256'],probe_sha256=sha(exe),vectors_sha256=sha(vec),samples_sha256=sha(data),log_sha256=sha(log),joins=joins,samples=len(rows),repeat_identical=True,negative_controls=3,classification_changed=False,full_cost_complete=False)
    with a.output.open('x') as f:json.dump(r,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals, three exact words',flush=True)


if __name__=='__main__':main()
