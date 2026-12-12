#!/usr/bin/env python3
"""Finite PDP6 Phase G gate and measured-image index for Phase H.

Reuse the source-bound V584 policy review and V585 layout acceptance.
Do not rerun the entire corpus or turn historical exhaustive flags into
new evidence. Compare V570 to V531, not the older V429 corpus baseline.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
ANCHORS = {
    'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json':
        'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4',
    'PDP6-GCC-PHASE-G5-ACCEPTANCE-20261209-V584.json':
        '6c7a1ab0bfccfa957d6e6a66f7b4a40850142b5bf573fed94feba4dc6f362d29',
    'PDP6-GCC-PHASE-G6-LAYOUT-20261209-V585.json':
        '4d43cd8bdc57c7e25f50bd63ba9526f629316da1414d74c711967ca0854ab337',
    'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json':
        '0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493',
    'PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json':
        '65f46933251d3bd965f43c499a1117f846dc8793d7d4033dffd4fd8b524571ce',
    'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json':
        'fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f',
    'PDP6-GCC-DAS-HOST-REQUALIFICATION-FINAL-20261206-V218.json':
        '4d8a988375a526e2f993c89d0ea97f6d9504196c14a8d86be3091d8069021193',
    'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':
        'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
}
OPTS = ('O0','O1','O2','Os')
PROFILE = set(itertools.product(('base','pdp6'),(71,72),OPTS))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path, digest):
    require(sha(path)==digest,'identity '+str(path))
    return json.loads(Path(path).read_text())


def ref(r):
    return read(r['path'],r['sha256'])


def jsonl(r):
    require(sha(r['path'])==r['sha256'],'corpus identity')
    rows=[json.loads(line) for line in Path(r['path']).read_text().splitlines()]
    result={(z['domain'],z['cell']):z for z in rows}
    require(len(rows)==len(result)==1386,'corpus extent')
    return result


def compare_objects(prefix,work,old,new):
    require(sha(old['assembly'])==old['new_sha256'] and
            sha(new['assembly'])==new['new_sha256'],'assembly identity')
    files=[]
    for tag,r in (('v531',old),('v570',new)):
        out=work/(tag+'.dobj')
        with (work/(tag+'.log')).open('wb') as log:
            subprocess.run([prefix/'bin/pdp10-dec-none-as','-c','-o',out,r['assembly']],
                           cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        files.append(sha(out))
    require(files[0]==files[1],'target object difference '+new['cell'])
    return files[0]


def check_matrix(r,dep,prefix):
    require(r['compiler_sha256']==dep['compiler_sha256'] and
            r['passed']==r['profiles']==16 and len(r['requirements'])==9,'G5/G6 matrix')
    require({(z['arch'],z['bits'],z['opt']) for z in r['rows']}==PROFILE,'profile extent')
    for n,h in r['source_sha256'].items():require(sha(ROOT/n)==h,'fixture '+n)
    for n,h in r['tool_sha256'].items():require(sha(prefix/'bin'/n)==h,'tool '+n)
    out=[]
    for z in r['rows']:
        require(z['status']=='PASS' and not z.get('errors'),'matrix failure')
        d=Path(r['work'])/z['profile']
        for n,k in [('test.s','assembly_sha256'),('test.dobj','object_sha256'),
                    ('guest.dxr','image_sha256'),('guest.map','map_sha256'),
                    ('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:
            require(sha(d/n)==z[k],'matrix artifact '+str(d/n))
        out.append(dict(profile=z['profile'],status='PASS',image_sha256=z['image_sha256']))
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir()
    d={int(n.rsplit('-V',1)[1][:-5]):read(M/n,h) for n,h in ANCHORS.items()}
    dep,g5,g6=d[572],d[584],d[585]
    gcc=ROOT.parent/'pdp10-gcc'
    for base,files in ((a.prefix,dep['installed_files']),(gcc,dep['source_sha256'])):
        for n,h in files.items():require(sha(base/n)==h,'installed/source '+n)
    for n,h in d[444]['tool_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    for n,h in g5['parents'].values():read(M/n,h)
    require(g5['compiler_sha256']==dep['compiler_sha256'] and
            g5['bounded_g5_reference_review_complete'] and g5['g5_control_flow_complete'] and
            not g5['failures'] and len(g5['rows'])==508,'G5 bounded review')
    require(Counter(r['status'] for r in g5['rows'])=={'bounded-reference-reviewed':508},'root dispositions')
    require(g5['root_counts']=={'dynamic':121,'lowering':104,'semantic':283} and
            g5['definition_counts']=={'candidate':533,'excluded':91,'metadata':6} and
            g5['static_paths']==450 and len(g5['dynamic_form_refs'])==553 and
            g5['direct_no_data_contexts']==126 and g5['direct_watched_contexts']==4306 and
            g5['runtime_members']==263 and len(g5['runtime_new_form_refs'])==33,'review extent')
    p581=read(M/'PDP6-GCC-PHASE-G5-CONTROL-20261209-V581.json',
              '0e9383bc74ff7147f3f68de3fc9e330f9f25fe5e4148ce6fbe742160b66498f2')
    matrix={'G5':check_matrix(p581,dep,a.prefix),'G6':check_matrix(g6,dep,a.prefix)}
    index=ref(dep['reports']['index-v567'])
    inv=ref(index['v531_reports']['inventory-v547'])
    require(not inv['unresolved_profile_atoms'],'unresolved profile guard')
    require(len(index['policy_index_negative_controls'])==9 and
            'stale-definition' in index['policy_index_negative_controls'] and
            'missing-encoded-form' in index['policy_index_negative_controls'] and
            'unsupported-opcode' in index['policy_index_negative_controls'],'negative controls')
    for n,h in index['price_policy_source_sha256'].items():
        if n!='gcc/config/pdp10/pdp10.c':require(sha(gcc/n)==h,'cost model '+n)
    for r in dep['reports'].values():ref(r)
    require(sha(dep['source_patch']['path'])==dep['source_patch']['sha256'],'V570 cost-only patch')
    old=jsonl(d[536]['corpus']['corpus-v534'])
    new=jsonl(dep['corpus'])
    gen=ref(index['v531_reports']['generators-v542'])
    gens={(r['domain'],r['cell']):r for r in gen['rows']}
    require(set(old)==set(new)==set(gens) and gen['counts']=={'PASS':1386},'compiler observer extent')
    changed=[];exact=0
    for key,r in new.items():
        z=old[key];v=gens[key]
        require(z['source_sha256']==r['source_sha256']==v['source_sha256'] and
                z['args']==r['args'] and z['new_sha256']==v['ordinary_assembly_sha256'],
                'V531 source/options '+str(key))
        require(sha(r['assembly'])==r['new_sha256'],'V570 assembly '+str(key))
        if z['new_sha256']==r['new_sha256']:exact+=1
        else:
            require(key[0]=='lowering','unexpected changed natural assembly')
            w=a.work/('difference-%02d'%len(changed));w.mkdir()
            changed.append(dict(domain=key[0],cell=key[1],object_sha256=compare_objects(a.prefix,w,z,r)))
    require(exact==1374 and len(changed)==12,'V531/V570 comparison')
    # Preserve the selected link and guest results for the 924 natural
    # cells, replacing only the 16 explicitly repaired V493 links.
    links=ref(d[457]['reports']['link-v450'])
    delta=ref(d[494]['reports']['rebind-v493'])
    rows={r['cell']:r for r in links['rows']}
    require(len(rows)==924 and len(delta['changed_packed_links'])==16,'natural result extent')
    require(all(r['status']=='PASS' for r in rows.values()),'prior guest result')
    rows.update({r['cell']:r for r in delta['changed_packed_links']})
    nat={n:r for (domain,n),r in new.items() if domain=='natural'}
    require(set(rows)==set(nat)==set(index['producer_current_rows']),'natural identity set')
    groups=defaultdict(dict);byopt=Counter()
    for n,r in sorted(rows.items()):
        z=nat[n]
        require(r['object_sha256']==index['producer_current_rows'][n]['object_sha256'],
                'retained root object '+n)
        match=re.search(r'-(71|72)-(base|pdp6)-(O0|O1|O2|Os)(?=-|$)',n)
        require(match is not None,'profile '+n)
        bits,arch,opt=match.groups()
        require('-march='+arch in z['args'] and '-mlong-long-'+bits+'bit' in z['args']
                and '-'+opt in z['args'],'target options '+n)
        family=n[:match.start()]+n[match.end():]
        key=(family,int(bits),arch)
        require(opt not in groups[key],'duplicate profile')
        groups[key][opt]=dict(cell=n,source_sha256=z['source_sha256'],args=z['args'],
            object_sha256=r['object_sha256'],image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],
            image_words=r['image_words'],steps=r['steps'],logs=r['logs'],selected=r['selected'])
        byopt[opt]+=1
    require(all(len({r['source_sha256'] for r in v.values()})==1 for v in groups.values()),'source pairing')
    require(len(groups)==256 and Counter(map(len,groups.values()))=={4:176,3:60,2:20},'group extent')
    require(sum(sum(r['image_words']) for r in rows.values())==3446021 and
            sum(r['steps'] for r in rows.values())==193085149,'retained totals')
    require({(arch,bits,opt) for (_,bits,arch),v in groups.items() for opt in v}==PROFILE,'G7 focused matrix')
    require(d[218]['host_das_requalified'] and d[218]['current_das_requalified'],'DAS scope')
    # Only the finite, reviewed source domain is accepted. No claim
    # about arbitrary inputs, exact whole-program timing, or other CPUs.
    criteria={
        'source_inventory':dict(passed=True,candidates=533,excluded=91,metadata=6,root_refs=508),
        'emitted_forms':dict(passed=True,dynamic=553,static=450,unresolved=0,
                            policy='V584 bounded references including V580 conditional timing'),
        'runtime_and_host_das':dict(passed=True,members=263,delta_members=8,
                                    policy='V218/V345/V347 plus V582/V583 current delta'),
        'identities_and_negative_controls':dict(passed=True,exact_assembly=exact,
                                               exact_object=len(changed),retained_controls=index['policy_index_negative_controls']),
        'unresolved_supported_entries':dict(passed=True,count=0),
        'G7_focused_matrix':dict(passed=True,profiles=len(PROFILE),natural_cells=len(rows),
                                 g5_g6_cells=32,g5_g6_model_runs=64),
    }
    complete=all(c['passed'] for c in criteria.values())
    report=dict(schema='gcc-pdp6-phase-g-final-v586',parents=ANCHORS,
                compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],
                script_sha256=sha(__file__),work=str(a.work),
                criteria=criteria,changed_assembly_object_proofs=changed,matrix=matrix,
                natural_by_opt=dict(byopt),natural_groups=[dict(test=k[0],bits=k[1],arch=k[2],variants=v) for k,v in sorted(groups.items())],
                source_complete=complete,full_phase_g_complete=complete,
                pdp6_pre_ka10_g_gate_complete=complete,release_ready=False,
                scope='Finite V54 supported PDP6/base compiler-generated form domain and focused G7 matrix. Historical G1-G4 family evidence retained via V584; not a new individual roadmap-fixture sweep. Final cross-CPU release, arbitrary states, and Phase H optimization quality excluded.')
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('GATE',complete,'V531/V570',exact,len(changed),'natural',len(rows),'groups',len(groups),'by opt',dict(byopt),flush=True)


if __name__=='__main__':main()
