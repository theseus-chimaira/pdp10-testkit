#!/usr/bin/env python3
"""Revalidate bounded wide arithmetic repair and the rejected candidates.

The reports retain distinct source/binary identities. Failed runs are
not positive evidence. Verify both simulator logs even on failure and
compare costs only for identical input sources with successful results.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
EXPERIMENTS = (
    ('v374','gcc-phase-g-div-precision-v373.00wytJDe','guests-v374','native-div-precision-v374','d3f9ddde912baff959f4295f53485025b5c09689802ab0f18c2a2f846c3ee396'),
    ('v376','gcc-phase-g-div-constant-v375.ciiRvABK','guests-v376','native-div-constant-v376','bfa1ea54823957ef3c10dd8eaae4614650e4a5c720ee892460e593023a50b33d'),
    ('v378','gcc-phase-g-wide-constant-v377-r2.v4Nm4vCI','guests-v378','native-div-mul-v378','043acfcbce9e728b6c600bb88e0b64f7c76426de0f4762c281b501359fc9a439'),
    ('v380','gcc-phase-g-wide-simplify-v380.C7kycSyz','guests-v380','native-wide-simplify-v380','83a12952abe230cbef6faeefba7150540a55c0c69f676912aa0149d57ece3c05'),
    ('v381','gcc-phase-g-wide-simplify-v380.C7kycSyz','unsigned-v381','wide-arith-constant-v381','19ba656f368990291e3a5a6a735e5b11db661c366369d073289f9a7e7bc6f53a'),
    ('v382','gcc-phase-g-wide-coeff-v382.gA0kk4oU','unsigned-v382','wide-arith-coeff-v382','6a5b26a71c95bc2418ff92b5da12aa201f5f60babf0ba9503b188c1dc38e116d'),
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path, digest):
    require(sha(path) == digest, 'report hash ' + str(path))
    return json.loads(path.read_text())


def verify(report, directory, source, trace=False):
    results = []
    for row in report['rows']:
        d = directory / row['cell']
        require(sha(d/'oracle.c') == (row.get('source_sha256') or source), str(d) + ' source')
        for file,key in (('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256')):
            require(sha(d/file) == row[key], str(d/file))
        if trace:
            require(sha(d/'plain.s') == row['assembly_sha256'] and sha(d/'trace.log') == row['trace_sha256'], str(d) + ' observer')
            c = Counter(tuple(map(int,m.groups())) for m in re.finditer(r'^LOWER370 (\d+) ([01])$', (d/'trace.log').read_text(), re.M))
            require(sorted([*k,n] for k,n in c.items()) == row['counts'], str(d) + ' events')
        addr = {k:int(v,8) for k,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
        a = (d/'aap.log').read_text().splitlines()
        s = (d/'simh.log').read_text()
        stop = re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} ([1-9][0-9]*)', a[0])
        require(stop and 'HALT instruction, PC: 000000' in s, str(d) + ' stop')
        values = []
        for i,k in enumerate(('__test_exit','fail_id')):
            x = re.fullmatch(r'P10RUN_WORD_V1 %d %06o ([0-7]{12})' % (i,addr[k]), a[i+1])
            require(x is not None, str(d) + ' AAP word')
            v = int(x[1],8)
            require(re.search(r'^CHECK '+k+r'\s*\n0*%o:\s+%012o\s*$' % (addr[k],v), s,re.M), str(d) + ' model disagreement')
            values.append(v)
        ok = row['status'] == 'PASS'
        require(values == [0,0] if ok else values[0] > 0 and values[1] > 0, str(d) + ' status')
        logs = {k+'_log_sha256':sha(d/(k+'.log')) for k in ('aap','simh')}
        if ok:
            require(logs == row['logs'], str(d) + ' logs')
        header = struct.unpack('<Q', (d/'guest.dxr').read_bytes()[8:16])[0]
        results.append(dict(cell=row['cell'],status=row['status'],source_sha256=sha(d/'oracle.c'),exit=values[0],fail_id=values[1],logs=logs,resident_words=(header>>18)+(header&0o777777),steps=int(stop[1]),object_sha256=row['object_sha256'],image_sha256=row['image_sha256'],map_sha256=row['map_sha256']))
    require(dict(Counter(x['status'] for x in results)) == report['counts'], 'report counts')
    return results


def cost(old,new):
    old = {r['cell']:r for r in old}
    rows = []
    for r in new:
        q = old[r['cell']]
        require(q['source_sha256']==r['source_sha256'], 'cost source')
        if r['status']==q['status']=='PASS':
            rows.append(dict(cell=r['cell'],resident_delta=r['resident_words']-q['resident_words'],steps_delta=r['steps']-q['steps'],same_image=r['image_sha256']==q['image_sha256']))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--work-root',type=Path,required=True)
    p.add_argument('--signed-sha256',required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); t=a.work_root
    parent=load(M/'PDP6-GCC-PHASE-G-LOWERING-RESIDUAL-20261208-V372.json','676b0d918fee9edfedb9ef4eb8243101574b251d8a0903b7a165674f13b429b9')
    prev=load(M/'PDP6-GCC-PHASE-G-LOWERING-REACH-20261208-V371.json',parent['parent_sha256'])
    for k,h in prev['installed_sha256'].items():require(sha(a.prefix/k)==h,'live '+k)
    for k,h in prev['tool_sha256'].items():require(sha(a.prefix/'bin'/k)==h,'tool '+k)
    w=t/'gcc-phase-g-lowering-residual-v372.axyMFdkY'; f=w/'residual-r3.json'
    r=load(f,'a2150205cd461aca22e04664c5b1420a4aab66eaf012f773e9629c40c503c53e')
    fixture=ROOT/'tests/semantic/regression/gcc-pdp6-lowering-residual-v373.c'
    require(sha(fixture)==r['source_sha256'] and sha(w/'runner-v372-r3.py')==r['script_sha256'],'expanded fixture/runner')
    base=verify(r,w/'guests-r3',sha(fixture),True)
    require([(x['exit'],x['fail_id']) for x in base if x['status']=='FAIL']==[(7,7)]*6,'original defect')
    items={}
    last=('v383','gcc-phase-g-wide-coeff-v382.gA0kk4oU','signed-v383','native-wide-replay-v383',a.signed_sha256)
    for version,dir,sub,script,digest in EXPERIMENTS+(last,):
        d=t/dir; f=d/('results-'+version+'.json'); r2=load(f,digest)
        require(sha(d/'cc1')==r2['candidate_cc1_sha256'] and sha(d/'expmed.c')==r2['candidate_source_sha256'],'compiler/source '+version)
        require(sha(ROOT/('tools/test-gcc-pdp6-'+script+'.py'))==r2['script_sha256'],'test '+version)
        require(sha(fixture)==r2['fixture_sha256'],'fixture '+version)
        result=verify(r2,d/sub,sha(fixture))
        items[version]=dict(report=str(f),report_sha256=digest,cc1_sha256=r2['candidate_cc1_sha256'],sources={n:sha(d/n) for n in ('expmed.c','simplify-rtx.c','combine.c') if (d/n).is_file()},script_sha256=r2['script_sha256'],counts=r2['counts'],successful_checks=r2['positive_word_checks'],rows=result)
        print(version,r2['counts'],[(x['cell'],x['fail_id']) for x in result if x['status']=='FAIL'],flush=True)
    require(items['v382']['counts']=={'PASS':16} and items['v383']['counts']=={'PASS':32},'repair not complete')
    require(items['v382']['cc1_sha256']==items['v383']['cc1_sha256'],'different final compiler')
    d=t/last[1]; patches={}
    for n in ('expmed','simplify-rtx','combine'):
        f=d/(n+'-v382-private.patch'); b=d/(n+'-before-v382.c'); s=d/(n+'.c')
        require(sha(b)==sha(ROOT.parent/'pdp10-gcc/gcc'/b.name.replace('-before-v382','')),'repository source changed '+n)
        diff=subprocess.run(['diff','-u',str(b),str(s)],capture_output=True,check=False);require(diff.returncode==1,'patch '+n); f.write_bytes(diff.stdout);patches[n]=dict(path=str(f),sha256=sha(f))
    out=dict(schema='gcc-pdp6-wide-arith-constant-v384',parent_sha256=sha(M/'PDP6-GCC-PHASE-G-LOWERING-RESIDUAL-20261208-V372.json'),expanded_report_sha256='a2150205cd461aca22e04664c5b1420a4aab66eaf012f773e9629c40c503c53e',expanded_results=base,experiments=items,patches=patches,comparisons=dict(signed=cost(items['v380']['rows'],items['v383']['rows']),unsigned=cost(items['v381']['rows'],items['v382']['rows'])),fresh_final_model_runs=96,final_checks=items['v382']['successful_checks']+items['v383']['successful_checks'],installed_unchanged=True,classification_changed=False,full_qualification_complete=False,script_sha256=sha(Path(__file__)))
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',out['fresh_final_model_runs'],out['final_checks'],sha(a.output),flush=True)


if __name__=='__main__':main()
