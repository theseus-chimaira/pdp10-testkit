#!/usr/bin/env python3
"""Reconcile complete bounded G4 coverage, without promoting exclusions."""
import argparse
import hashlib
import json
from pathlib import Path

M=Path(__file__).resolve().parents[1]/'manifests'
NAMES={
    'build':'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json',
    'words':'PDP6-GCC-RUNTIME-WORDS-20261205-V165.json',
    'deps':'PDP6-GCC-RUNTIME-DEPENDENCIES-20261205-V166.json',
    'int':'PDP6-GCC-RUNTIME-INTEGER-REBASE-20261205-V167.json',
    'int_exec':'PDP6-GCC-RUNTIME-INTEGER-REPLAY-20261205-V167.json',
    'float':'PDP6-GCC-RUNTIME-FLOAT-REBASE-20261205-V168.json',
    'float_exec':'PDP6-GCC-RUNTIME-FLOAT-REPLAY-20261205-V168.json',
    'compat':'PDP6-GCC-RUNTIME-COMPAT-20261205-V169.json',
    'core':'PDP6-GCC-RUNTIME-CORE-20261205-V170A.json',
    'optional':'PDP6-GCC-RUNTIME-OPTIONAL-20261205-V171A.json',
    'console':'PDP6-GCC-RUNTIME-CONSOLE-LINK-20261205-V171A.json',
}


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    refs={k:sha(M/v) for k,v in NAMES.items()}
    reports={k:json.loads((M/v).read_text()) for k,v in NAMES.items()}
    for key,field,parent in (
        ('words','parent_sha256','build'),('deps','parent_sha256','words'),
        ('deps','build_sha256','build'),('int_exec','parent_sha256','deps'),
        ('int','replay_sha256','int_exec'),('float_exec','parent_sha256','deps'),
        ('float','replay_sha256','float_exec'),('float','integer_rebase_sha256','int'),
        ('compat','prior_sha256','float'),('core','prior_sha256','compat'),
        ('optional','prior_sha256','core'),('console','parent_sha256','core')):
        require(reports[key][field]==refs[parent],'ancestry '+key)
    sources={};tools={}
    for k,r in reports.items():
        for field,target,base in (('source_sha256',sources,a.git_root),
                                  ('tools_sha256',tools,a.prefix/'bin')):
            for name,h in r[field].items():
                require(sha(base/name)==h,'identity drift '+k+':'+name)
                require(name not in target or target[name]==h,'conflict '+name)
                target[name]=h
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    build=reports['build']['archives']
    require(len(build)==20,'archive count')
    members={}
    for key,r in build.items():
        require(sha(lib/key)==r['sha256'],'archive drift '+key)
        for m in r['members']:
            members[key,m['offset']]=m
    require(len(members)==263,'member count')
    traced={(r['archive'],r['offset']):r for r in reports['words']['rows']}
    require(set(traced)==set(members),'trace domain')
    deps={}
    for r in reports['deps']['rows']:
        key=(r['archive'],r['offset'])
        require(key in members and r['object_sha256']==members[key]['object_sha256'],'dependency identity')
        require(len(r['cells'])==2,'link domain')
        deps.setdefault(key,[]).append(r['arch'])
    require(set(deps)==set(members),'dependency domain')
    result=[]
    static={'excluded-extended','validated-data','unsupported-dummy'}
    for c in reports['optional']['coverage']:
        key=(c['archive'],c['offset']);m=members[key]
        require(c['object_sha256']==m['object_sha256']==traced[key]['object_sha256'],'object identity')
        require(not c['remaining_exports'],'remaining export')
        disposition={}
        for field in ('direct_integer_exports','direct_float_exports','core_exports','optional_exports'):
            for name in c.get(field,[]):disposition[name]=field
        for name,status in c.get('compatibility',{}).items():
            require(status in static|{'terminal-exercised','direct-compat-exercised','local-table-exercised'},'unknown disposition')
            disposition[name]=status
        require(set(disposition)=={e['name'] for e in m['exports']},'export gap '+str(key))
        require(disposition,'empty disposition')
        category='static-or-excluded' if set(disposition.values())<=static else 'guest-evidence'
        result.append(dict(archive=key[0],offset=key[1],object_sha256=m['object_sha256'],
            disposition=disposition,category=category,dependency_profiles=sorted(deps[key]),
            text_classes=traced[key]['text_classes']))
    require(len(result)==len({(r['archive'],r['offset']) for r in result})==263,'final coverage')
    guest=[r for r in result if r['category']=='guest-evidence']
    structural=[r for r in result if r['category']=='static-or-excluded']
    require(len(guest)==235 and len(structural)==28,'coverage counts')
    unique={r['object_sha256'] for r in result}
    require(len(unique)==150,'distinct domain')
    sources[str(Path(__file__).resolve().relative_to(a.git_root.resolve()))]=sha(Path(__file__))
    execution=[reports[k] for k in ('int_exec','float_exec','compat','core','optional')]
    report=dict(schema='gcc-pdp6-runtime-final-g4-v171a',evidence_sha256=refs,
        source_sha256=sources,tools_sha256=tools,
        archive_sha256={k:r['sha256'] for k,r in build.items()},coverage=result,
        member_instances=len(result),distinct_objects=len(unique),guest_member_instances=len(guest),
        guest_distinct_objects=len({r['object_sha256'] for r in guest}),
        static_member_instances=len(structural),
        static_distinct_objects=len({r['object_sha256'] for r in structural}),
        guest_matrix_links=sum(r['links'] for r in execution),
        guest_runs=sum(r['guest_runs'] for r in execution),
        genuine_console_link_cases=reports['console']['link_cases'],
        genuine_console_negative_cases=reports['console']['negative_cases'],
        g4_bounded_complete=True,source_complete=False,deployment_ready=False,
        limitations=['Finite witnesses; no complete dynamic path or timing proof.',
                     'Console guest execution uses mock WRITECHAR; genuine monitor veneer link only.',
                     'Extended addressing and unsupported dummy division excluded.'])
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print({k:v for k,v in report.items() if k.endswith(('instances','objects','links','runs','cases'))})


if __name__=='__main__':main()
