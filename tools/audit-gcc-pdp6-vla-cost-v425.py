#!/usr/bin/env python3
"""Bind measured VLA image costs to the repaired compiler's exact objects.

Compare the historical linked image and the actual v406 guest image.
The v420 corpus establishes object identity with v417. Counts are summed
across test cells, not an estimate of memory or elapsed time of one program.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
O=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-corpus-cost-v366.py'))['O']
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h):
    assert sha(p)==h,p
    return json.loads(Path(p).read_text())
def stats(p):
    z=O['words'](p)
    total,bss=z[1]>>18,z[1]&0o777777
    text=z[2]>>18
    assert 0<=text<=total and len(z)==3+total+(total+35)//36
    return [text,total-text,bss]
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--candidate',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();d=a.candidate.resolve()
    m=ROOT/'manifests'
    old=load(m/'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json','32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5')
    prev=load(m/'PDP6-GCC-PHASE-G-ABI-CORPUS-20261208-V408.json','4d4703abd8874ddd879fcf4892afda4348e3ff84a0ac0b851b7258e29d0d2424')
    ctx=load(Path(old['work'])/'context-v362.json',old['reports']['context-v362.json'])
    prior=load(Path(prev['reports']['corpus']['path']),prev['reports']['corpus']['sha256'])
    replay=json.loads((d/'corpus-v420.json').read_text())
    csha=sha(d/'build-v417/gcc/cc1')
    assert replay['candidate_cc1_sha256']==csha
    assert replay['counts']=={'PASS':1386}
    pr={(r['domain'],r['cell']):r for r in prior['rows']}
    rr={(r['domain'],r['cell']):r for r in replay['rows']}
    rows=[];total=Counter()
    for x in prev['changed_vla_objects']:
        name=x['cell'];key=('lowering','stack/'+name)
        source=next(t for t in ctx['rows'] if (t['domain'],t['cell'])==key)
        od=Path(old['work'])/'context-v362/lowering/stack'/name
        nd=Path(prev['work'])/'vla-v406'/name/'aap'
        assert sha(od/'guest.dxr')==source['image_sha256']
        assert sha(od/'guest.map')==source['map_sha256']
        assert sha(od/'aap.log')==source['logs']['aap_log_sha256']
        assert sha(od/'simh.log')==source['logs']['simh_log_sha256']
        assert sha(nd/'p10run-002-stack-v406.dobj')==x['object_sha256']
        assert rr[key]['historical_equivalence'] in ('EXACT','OBJECT_IDENTICAL')
        assert rr[key]['old_assembly_sha256']==pr[key]['assembly_sha256']['system']
        # The candidate replay retained the same object; if debug
        # presentation changed, check the explicitly assembled bytes.
        if rr[key]['historical_equivalence']=='OBJECT_IDENTICAL':
            assert sha(d/'corpus-v420/audit/lowering/stack'/name/'current.dobj')==x['object_sha256']
        ow=stats(od/'guest.dxr');nw=stats(nd/'stack-v406.dxr')
        os=int((od/'aap.log').read_text().splitlines()[0].split()[-1])
        rp=nd/'stack-v406.report.txt'
        ns=int(re.search(r'P10RUN_STOP_V1 HALT [0-7]+ (\d+)',rp.read_text())[1])
        assert 'result=PASS' in rp.read_text()
        assert 'result=PASS' in (nd.parent/'simh/stack-v406.report.txt').read_text()
        row=dict(cell=name,old_words=ow,new_words=nw,old_steps=os,new_steps=ns,words_delta=sum(nw)-sum(ow),steps_delta=ns-os,old_image_sha256=source['image_sha256'],new_image_sha256=sha(nd/'stack-v406.dxr'),object_sha256=x['object_sha256'],report_sha256=sha(rp))
        rows.append(row);total.update(words_delta=row['words_delta'],steps_delta=row['steps_delta'])
    assert len(rows)==8 and total=={'words_delta':-28,'steps_delta':36}
    result=dict(schema='gcc-pdp6-vla-cost-v425',compiler_sha256=csha,corpus_sha256=sha(d/'corpus-v420.json'),rows=rows,summary=dict(total),full_cost_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',dict(total))
if __name__=='__main__':main()
