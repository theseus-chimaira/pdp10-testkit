#!/usr/bin/env python3
"""Revalidate every retained integer runtime execution and exact link."""
import argparse
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'))
sha,require,O=T['sha'],T['require'],T['O']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','report','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    r=json.loads(a.report.read_text())
    require(r['parent_sha256']==sha(T['PARENT']) and
            r['build_sha256']==sha(T['BUILD']) and
            r['tool_sha256']==sha(ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'),
            'report ancestry')
    for k,h in r['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in r['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    build=json.loads(T['BUILD'].read_text())
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    arcs={}
    for k,v in build['archives'].items():
        require(sha(lib/k)==v['sha256'],'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    crt=w/'crt.dobj'
    require(sha(crt)==r['crt_sha256'],'CRT identity')
    jobs=[]
    for bits in (71,72):
        for name,rows in sorted(T['cases'](bits).items()):
            for j in range(0,len(rows),128):
                for arch in ('base','pdp6'):
                    jobs.append((bits,arch,name,j,rows[j:j+128]))
    require(len(jobs)==len(r['rows'])==190,'matrix count')
    evidence=[]
    direct={}
    for x,(bits,arch,name,j,vectors) in zip(r['rows'],jobs):
        raw='raw72/' if bits==72 else ''
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        libc=raw+'freestanding/libp10c-v2.a'
        require((x['bits'],x['arch'],x['symbol'],x['batch'],x['vectors'],x['archive'])==
                (bits,arch,name,j,len(vectors),key),'profile identity')
        d=w/('%d-%s-%s-%04d'%(bits,arch,name,j))
        src=d/'oracle.s';obj=d/'oracle.dobj';dxr=d/'guest.dxr';mp=d/'guest.map'
        require(src.read_text()==T['V']['assembly'](name,vectors),'oracle text drift')
        for f,k in ((src,'input_sha256'),(obj,'object_sha256'),(dxr,'image_sha256'),(mp,'map_sha256')):
            require(sha(f)==x[k],'artifact drift '+str(f))
        resolved,selected,defs=O['resolve'](
            [O['object_data'](O['words'](f)) for f in (crt,obj)],
            {k:arcs[k] for k in (libc,key)})
        require([list(t) for t in selected]==x['selected'],'extraction drift')
        off=arcs[key]['index'][name]
        member=next(m for m in build['archives'][key]['members'] if m['offset']==off)
        require((key,off) in selected and x['offset']==off and
                x['member_sha256']==member['object_sha256'],'provider drift')
        tw,dw,bw,addr,image=O['replay_image'](resolved,defs,0o1000)
        require(dict((s,int(v,8)) for s,v in (l.split() for l in mp.read_text().splitlines()))==addr,
                'map replay')
        want=[T['D']['sixbit']('DXR2  ')&~T['D']['MASK'],
              T['D']['halves'](tw+dw,bw),
              T['D']['halves'](tw,T['D']['sixbit']('TX2   ')>>18),
              *image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](dxr))==want and
                O['replay_entry'](resolved,addr,0o1000,tw+dw)==0o1000,'DXR replay')
        aap=d/'aap-v103.log';simh=d/'simh-v103.log'
        al=aap.read_text().splitlines();sl=simh.read_text()
        require(bool(re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',al[0])),
                'AAP stop')
        require('HALT instruction, PC: 000000' in sl,'SIMH stop')
        for i,s in enumerate(('__test_exit','fail_id')):
            require(al[i+1]=='P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[s]) and
                    re.search(r'^CHECK '+s+r'\s*\n0*%o:\s+000000000000\s*$'%addr[s],sl,re.M),
                    'guest result')
        require(x['aap_pass'] and x['simh_pass'],'missing execution')
        direct.setdefault((key,off),set()).add(name)
        evidence.append(dict(archive=key,offset=off,symbol=name,batch=j,
            image_sha256=x['image_sha256'],aap_log_sha256=sha(aap),simh_log_sha256=sha(simh)))
    coverage=[]
    for key,v in sorted(build['archives'].items()):
        for m in v['members']:
            names=sorted(direct.get((key,m['offset']),()))
            coverage.append(dict(archive=key,offset=m['offset'],member=m['member'],
                object_sha256=m['object_sha256'],direct_integer_exports=names,
                remaining_exports=sorted({e['name'] for e in m['exports']}-set(names)),
                status='direct-integer-exercised' if names else 'not-directly-exercised-v167'))
    require(len(coverage)==263 and len(direct)==84 and
            sum(len(v) for v in direct.values())==96,'coverage identity')
    hashes={c['object_sha256'] for c in coverage if c['direct_integer_exports']}
    require(len(hashes)==44 and r['direct_member_instances']==84 and
            r['distinct_direct_objects']==44,'distinct count')
    require(r['oracle_calls']==2*sum(x['vectors'] for x in r['rows'])==33352 and
            r['guest_runs']==380 and r['links']==190,'execution count')
    report=dict(schema='gcc-pdp6-runtime-integer-rebase-v167',
        parent_sha256=r['parent_sha256'],replay_sha256=sha(a.report),
        tool_sha256=sha(Path(__file__)),source_sha256=r['source_sha256'],
        tools_sha256=r['tools_sha256'],coverage=coverage,evidence=evidence,
        direct_member_instances=84,distinct_direct_objects=44,
        remaining_member_instances=179,remaining_distinct_objects=106,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('190 exact retained image/map replays and 380 guest results verified; 263 member statuses bound')


if __name__=='__main__':main()
