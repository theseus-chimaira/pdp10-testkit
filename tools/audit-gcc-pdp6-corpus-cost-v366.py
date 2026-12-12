#!/usr/bin/env python3
"""Compute resident-word and AAP step deltas from verified actual images.

This ledger is a measured corpus comparison, not a complete per-context
nominal timing proof. Do not equate step counts with elapsed execution
cost. Preserve the optional-archive tradeoffs separately.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-clean-context-v362.py'))
O,C,LIB,require=(V[k] for k in ('O','C','LIB','require'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json':'32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
 'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json':'0cf0c1b69599c60e23374669164f2f36763bb1fa445722f3c1062ad0eeb4f950',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json':'328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
 'PDP6-GCC-PHASE-G-POINTER-SIZE-20261208-V353.json':'8f4f0f01a912c1a85eb70ee0d18b2cf42e345f209ca0c76c5625d1d4063cd35d',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    clean,sel,nat,orig,opt=[load(M/n,h) for n,h in ANCHORS.items()];cw=Path(clean['work']);nw=Path(nat['work']);sw=Path(sel['work']);cc=cw/'prefix-v361'/LIB/'cc1'
    def bind():
        for k,h in clean['installed_sha256'].items():require(sha(prefix/k)==h,'install '+k)
        for k,h in clean['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool '+k)
        require(sha(cc)==clean['candidate_cc1_sha256'],'candidate compiler')
    bind();ctx=load(cw/'context-v362.json',clean['reports']['context-v362.json']);current={x['cell']:x for x in ctx['rows'] if x['domain']=='natural'};s=load(sw/'selection.json',sel['reports']['selection.json']);q={x['cell']:x for x in load(nw/'linked.json',nat['reports']['linked.json'])['rows']};g={x['cell']:x for x in load(nw/'guests.json',nat['reports']['guests.json'])['rows']};old={x['cell']:x['candidate'] for x in load(Path(orig['private_work'])/'compare-v325.json',orig['reports']['compare-v325.json'])['rows']};require(len(current)==len(s['rows'])==len(q)==len(g)==len(old)==924,'extent')
    def image(d,h,m,logs):
        f=d/'guest.dxr';mp=d/'guest.map';require(sha(f)==h and sha(mp)==m,'image/map identity');addr={s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())};require(C['verify_logs'](d,addr,0)==logs,'guest identity');z=O['words'](f);total,bss=z[1]>>18,z[1]&0o777777;text=z[2]>>18;require(0<=text<=total and len(z)==3+total+(total+35)//36,'DXR extent');return [text,total-text,bss],int((d/'aap.log').read_text().splitlines()[0].split()[-1])
    rows=[];byopt=defaultdict(Counter);tot=Counter()
    for x in s['rows']:
        n=x['cell'];z=q[n];y=g[n];t=current[n];d=cw/'context-v362/natural'/n;require(sha(d/'oracle.dobj')==t['object_sha256']==x['object_sha256'] and sha(d/'oracle.c')==t['source_sha256']==z['source_sha256'],'root identity');art=nw/'guests'/n if y['status']=='FRESH_PASS' else Path(old[n]['artifact']);logs={k:y[k] for k in ('aap_log_sha256','simh_log_sha256')} if y['status']=='FRESH_PASS' else dict(zip(('aap_log_sha256','simh_log_sha256'),y['logs']));ow,os=image(art,z['image_sha256'],z['map_sha256'],logs);require(ow==z['image_words'] and os==y['steps'],'old costs');nwds,ns=image(Path(x['prior_artifact']),x['image_sha256'],x['map_sha256'],x['logs']);dw=sum(nwds)-sum(ow);ds=ns-os;require(dw<=0,'resident regression '+n);row=dict(cell=n,opt=x['opt'],old_words=ow,new_words=nwds,old_steps=os,new_steps=ns,words_delta=dw,steps_delta=ds,old_image_sha256=z['image_sha256'],new_image_sha256=x['image_sha256'],old_map_sha256=z['map_sha256'],new_map_sha256=x['map_sha256'],current_object_sha256=t['object_sha256']);rows.append(row);counts=dict(cells=1,old_words=sum(ow),new_words=sum(nwds),old_steps=os,new_steps=ns,words_delta=dw,steps_delta=ds,smaller=int(dw<0),larger=int(dw>0),fewer_steps=int(ds<0),more_steps=int(ds>0));tot.update(counts);byopt[x['opt']].update(counts)
    require(tot['words_delta']==-19668 and tot['steps_delta']==-1392775 and tot['smaller']==588 and tot['fewer_steps']==572 and tot['more_steps']==16,'cost totals');reg=[r for r in rows if r['steps_delta']>0];require(all(r['words_delta']<0 for r in reg),'uncompensated step regression');archives=[]
    def size(p):
        z=O['archive'](p);return [sum(len(x['text']) for x in z['members'].values()),sum(len(x['data']) for x in z['members'].values()),sum(x['bss'] for x in z['members'].values())]
    for x in opt['archive_rows']:
        k=x['archive'];name=Path(k).name;path=cw/('raw' if k.startswith('raw72/') else 'native')/name;before=prefix/LIB/k;require(sha(path)==clean['archive_sha256'][str(path.relative_to(cw))],'archive candidate');before_size,after_size=size(before),size(path);require(before_size==x['installed'] and after_size==x['candidate'],'archive sizes');archives.append(dict(archive=k,installed_sha256=sha(before),candidate_sha256=sha(path),installed=before_size,candidate=after_size,corrected_v322=x['baseline'],words_delta=sum(after_size)-sum(before_size),delta_vs_v322=sum(after_size)-sum(x['baseline'])))
    require(len(archives)==8 and sum(r['words_delta'] for r in archives)==482 and sum(r['delta_vs_v322'] for r in archives)==-196,'archive totals');bind();out=dict(schema='gcc-pdp6-corpus-cost-v366',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=clean['candidate_cc1_sha256'],rows=rows,summary=dict(tot),by_opt={k:dict(v) for k,v in sorted(byopt.items())},step_regressions=reg,optional_archives=archives,optional_archive_delta_vs_installed=482,optional_archive_delta_vs_v322=-196,classification_changed=False,acceptance_complete=False,full_cost_complete=False)
    with p_output(a.output) as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',dict(tot),'optional delta +482 vs installed, -196 vs corrected v322',flush=True)


def p_output(path):
    return path.open('x')


if __name__=='__main__':main()
