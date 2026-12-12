#!/usr/bin/env python3
"""Rebind exact prior natural form oracles to the installed v348 links.

The five absent keys are not new instructions or classifications. Their
complete observed word populations match the previous qualified fixtures.
Replay the exact independent probes and verify timing and request streams
against the immutable historical artifacts and current oracle sources.
"""
import argparse
import csv
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-ildb-v293.py'))
sha,require=V['sha'],V['require']
ANCHORS={
 'PDP6-GCC-NATURAL-FORM-WORD-PRICE-20261207-V292.json':'bf4eb438864cc61f3dda4c1c569d6b1292d4ead01b92cffef1e869115116b596',
 'PDP6-GCC-ILDB-DIRECT-20261207-V293.json':'29b6ab326fb4712dba093ec21e8232aae3d83aa0086be2ef3eb3cb6c9f53a871',
 'PDP6-GCC-ILDB-CARRY-20261207-V294.json':'5d0f93bc48f1ccc4708bc57745211a5d7998b6acf1993aff1774084aaecdf94f',
 'PDP6-GCC-STATIC-WORD-20261206-V231.json':'f523d4a452183368fb91ab4f5b3b54d7e7e9f7ba1a0664ce168495628f3f0395',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','linked','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';require(sha(a.linked)=='32714355aa4c0a0b17223d66ec278ae27a686d9556ddb5496a81b279f4e55a72','linked report');r=json.loads(a.linked.read_text());sources={}
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    word,ildb,carry,static=[load(M/n,h) for n,h in ANCHORS.items()];ww=Path(word['private_work']);iw=Path(ildb['private_work']);wr=load(ww/'word-price-v292.json',word['reports']['word-price-v292.json']);ir=load(iw/'matrix-v293.json',ildb['report_sha256']);cr=load(iw/'carry-v294.json',carry['reports']['carry-v294.json']);require(cr['parent_report_sha256']==ildb['report_sha256'] and carry['parent_sha256']==ANCHORS['PDP6-GCC-ILDB-DIRECT-20261207-V293.json'],'ILDB ancestry')
    for report in (wr,ir,static):
        for k,h in report['source_sha256'].items():require(k not in sources or sources[k]==h,'conflicting oracle sources');sources[k]=h
    def bind():
        for k,h in r['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
        for k,h in sources.items():require(sha(ROOT.parent/k)==h,'oracle drift '+k)
    bind();require(sha(ROOT/'tools/audit-gcc-pdp6-natural-form-word-price-v292.py')==wr['script_sha256'] and sha(ROOT/'tools/audit-gcc-pdp6-ildb-v293.py')==ir['script_sha256'] and sha(ROOT/'tools/audit-gcc-pdp6-ildb-carry-v294.py')==cr['script_sha256'],'oracle generators');require(sha(V['SOURCE'])==ir['oracle_sha256'],'ILDB oracle')
    missing={tuple(x['form']):x for x in r['unknown_forms']};require(len(missing)==5 and not r['runtime_unknown'],'form domain');joins=[];jobs=[]
    for kind,g in wr['groups'].items():
        base=ww/'word-price-v292'/kind;require(sha(base/'probe')==g['probe_sha256'] and sha(base/'vectors.tsv')==g['vectors_sha256'] and sha(base/'samples.tsv')==sha(base/'repeat.tsv')==g['samples_sha256'],'word artifact');lines=(base/'vectors.tsv').read_text().splitlines();samples=(base/'samples.tsv').read_text().splitlines();require(len(lines)==g['samples'] and len(samples)==len(lines)+1,'word sample extent');selected=[]
        for x in wr['joins']:
            if x['group']!=kind or tuple(x['form']) not in missing:continue
            f=tuple(x['form']);q=missing.pop(f);require(x['words']==q['words'] and x['instances']==q['instances'],'exact word population');ids=list(range(x['first'],x['last']+1));selected.extend(ids);joins.append(dict(form=list(f),words=q['words'],instances=q['instances'],kind=kind,samples=len(ids),historical_range=[ids[0],ids[-1]],source_report_sha256=word['reports']['word-price-v292.json']))
        jobs.append((kind,base,[lines[i] for i in selected],[samples[0],*[samples[i+1] for i in selected]],None,g['probe_sha256']))
    q=missing.pop(tuple(ir['form']));require(not missing and q['words']==[[ir['word'],ir['instances']]] and q['instances']==ir['instances'],'ILDB word population')
    for kind,base,report in [('ildb-direct',iw/'matrix-v293',ir),('ildb-carry',iw/'carry-v294',cr)]:
        for n,h in report['artifacts'].items():require(sha(base/n)==h,'ILDB artifact '+n)
        require(report['requests']==5*report['samples'],'request extent');lines=(base/'vectors.tsv').read_text().splitlines();samples=(base/'samples.tsv').read_text().splitlines();require(len(lines)==report['samples'] and len(samples)==len(lines)+1,'ILDB sample extent');jobs.append((kind,base,lines,samples,(base/'samples.log').read_bytes(),report['artifacts']['probe']))
    joins.append(dict(form=ir['form'],words=q['words'],instances=q['instances'],kind='ildb',samples=ir['samples']+cr['samples'],requests=ir['requests']+cr['requests'],scope=[ir['scope'],carry['scope']]))
    results={}
    for kind,base,vec,samples,requests,ph in jobs:
        d=w/kind;d.mkdir();v=d/'vectors.tsv';s=d/'samples.tsv';log=d/'requests.log';v.write_text('\n'.join(vec)+'\n');expected=('\n'.join(samples)+'\n').encode();require(sha(base/'probe')==ph,'probe identity')
        with v.open('rb') as i,s.open('wb') as o,log.open('wb') as e:subprocess.run([base/'probe'],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
        require(s.read_bytes()==expected,'timing/result difference '+kind)
        if requests is not None:require(log.read_bytes()==requests,'ordered requests changed '+kind)
        else:require(not log.read_bytes(),'unexpected probe diagnostics')
        results[kind]=dict(samples=len(vec),requests=0 if requests is None else 5*len(vec),vectors_sha256=sha(v),samples_sha256=sha(s),requests_sha256=sha(log),probe_sha256=ph,independent_historical_oracle_exact=True);print('PASS',kind,len(vec),'intervals',results[kind]['requests'],'requests',flush=True)
    bind();out=dict(schema='gcc-pdp6-natural-price-v348',linked_sha256=sha(a.linked),script_sha256=sha(__file__),parent_sha256=ANCHORS,source_sha256=sources,joins=joins,results=results,forms=5,samples=sum(x['samples'] for x in results.values()),requests=sum(x['requests'] for x in results.values()),retained_negative_controls=word['negative_controls']+carry['aggregate_negative_controls'],full_context_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['samples'],'exact intervals',out['requests'],'ordered requests',flush=True)

if __name__=='__main__':main()
