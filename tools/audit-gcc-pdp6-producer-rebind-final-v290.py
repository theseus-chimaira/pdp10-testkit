#!/usr/bin/env python3
"""Reconcile the remaining historical producer and scalar observer grid.

Only the eight explicitly reviewed derived call-site mappings are
accepted. Compare every counter in its original cell. The changed
object scope is bound separately by the v289 and v290 reports.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
OLD = 'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
PARENT = '0a2c069e957a2d5f5534da44ee2c7e06190f5b14604b26cb0cafaf2906ecfb2a'
LATE = '184a7c252ac8b9eb9db42aa6dba6078308b6830a43432bdbef9321d6b6ec0f6b'
WRAPPERS = ((12174,12696,'pos'), (12210,12738,'0'), (12235,12766,'0'))
DF = ('caller','site','store','sign','width','pos','reg_mode','reg','operand_mode','operand','nested','derived','reconstruct','reload_completed','count')
SF = ('branch','mode','address','scalar_flag','in_struct','volatile','metadata','type','precision','align','offset','size','caller','site','reload_completed','count')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def counter(rows, fields):
    c = Counter()
    for r in rows:
        c[tuple(r[k] for k in fields[:-1])] += r['count']
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ('build','prefix','old-source','scan-report','trace-work',
              'trace-report','late-report','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a = ap.parse_args()
    f = M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    p = M/'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json'
    require(sha(f)==OLD and sha(p)==PARENT and sha(a.late_report)==LATE,'manifest anchors')
    old = load(f)
    parent = load(p)
    g = M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(g)==parent['parent_sha256'],'guest parent')
    guest = load(g)
    require(sha(a.scan_report)==guest['reports']['scan-r2-v288.json'],'scan report')
    scan = {r['cell']:r for r in load(a.scan_report)['rows']}
    prior = Path(parent['private_work'])
    q = prior/'sites-r2-v289.json'
    require(sha(q)==parent['reports'][q.name],'v289 site maps')
    sites = load(q)
    changed = prior/'producer-changed-v289.json'
    require(sha(changed)==parent['reports'][changed.name],'v289 producer report')
    change_report = load(changed)
    r = load(a.trace_report)
    require(r['counts']=={'PASS_TRACE':844} and r['scalar_cells']==320 and r['scope']=='unchanged','trace extent')
    cc = a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==sha(a.build/'cc1')==r['cc1_sha256']==parent['cc1_sha256'],'compiler')
    require(sha(ROOT/'tools/audit-gcc-pdp6-producer-delta-v289.py')==r['script_sha256']==parent['scripts']['audit-gcc-pdp6-producer-delta-v289.py'],'trace script identity')
    src = ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c'
    require(sha(src)==sites['source_sha256']['new'] and sha(a.old_source)==sites['source_sha256']['old'],'source identity')
    recog = a.build/'insn-recog.c'
    old_recog = Path(old['compiler_build'])/'insn-recog.c'
    require(sha(recog)==sites['source_sha256']['new_recog'] and sha(old_recog)==sites['source_sha256']['old_recog'],'recognizer identity')
    require(subprocess.check_output([a.build/'genrecog','pdp10.md'],cwd=src.parent,stderr=subprocess.DEVNULL)==recog.read_bytes(),'recognizer regeneration')
    before = {}
    for n,h in old['manifests'].items():
        if not (re.fullmatch(r'PDP6-GCC-PROVENANCE-\d{3}-20261207-V261.json',n)
                or n=='PDP6-GCC-SUPPLEMENTARY-PROVENANCE-20261207-V261.json'):
            continue
        require(sha(M/n)==h,'old producer report '+n)
        for t in load(M/n)['rows']:
            require(t['cell'] not in before,'duplicate old cell')
            before[t['cell']]=t
    require(len(before)==924,'old producer domain')
    require({t['cell'] for t in r['rows']}=={k for k,t in scan.items() if t['status']=='IDENTICAL_ASSEMBLY'},'unchanged cells')
    require({t['cell'] for t in change_report['rows']}=={k for k,t in scan.items() if t['status']=='CHANGED_OBJECT'},'changed cells')
    require(len(set(before))==len(scan)==924,'full domain')
    dm = {}
    maps = []
    # Reuse the five exact call-site context matches independently
    # established in v289. All five caller names are unchanged.
    names = {12633:'pdp10_output_insv',10079:'pdp10_output_load_unsigned_byte',
             12489:'pdp10_output_extzv',12457:'pdp10_output_extzv',
             10397:'pdp10_output_store_byte'}
    ol = a.old_source.read_text().split('\n')
    nl = src.read_text().split('\n')
    for s in sites['site_maps']:
        if s['file']!='pdp10.c':
            continue
        u,v=s['old'],s['new']
        require(u in names,'unexpected call-site map')
        require('\n'.join(ol[u-3:u+2])==s['context']== '\n'.join(nl[v-3:v+2]),'exact source context')
        dm[names[u],'pdp10.c:'+str(u)]=(names[u],'pdp10.c:'+str(v))
        maps.append(s)
    require(len(dm)==5,'direct call maps')
    for u,v,pos in WRAPPERS:
        args='output_bitfield_move(asm_out_file,insn,0,0,operands[0],mem,BITS_PER_UNIT,'+pos+')'
        oldcall='return'+args+';'
        newcall='returnemit?'+args+':"";'
        norm=lambda x:re.sub(r'\s+','',x)
        require(norm(''.join(ol[u-1:u+1]))==oldcall,'old extraction call '+str(u))
        require(norm(''.join(nl[v-1:v+2]))==newcall,'new extraction call '+str(v))
        require(norm(nl[v-2])=='*words=pdp10_memory_bitfield_words(mem,BITS_PER_UNIT,'+pos+');','length query guard')
        dm['pdp10_output_lshiftrt_memory','pdp10.c:'+str(u)]=('pdp10_lshiftrt_memory','pdp10.c:'+str(v))
        maps.append(dict(file='pdp10.c',old=u,new=v,old_caller='pdp10_output_lshiftrt_memory',
                         new_caller='pdp10_lshiftrt_memory',arguments=args,emit_guard=True))
    require(len(dm)==8,'call-site map extent')
    totals=Counter()
    scalar_sites=set()
    rows=[]
    for t in r['rows']:
        name=t['cell']
        b=before[name]
        s=scan[name]
        d=a.trace_work/name
        require(t['status']=='PASS_TRACE' and t['assembly_sha256']==b['assembly_sha256']==s['assembly_sha256'],'assembly '+name)
        require(sha(d/'oracle.s')==t['assembly_sha256'] and sha(d/'trace.log')==t['trace_log_sha256'],'trace artifacts '+name)
        require(sha(d/'oracle.c')==b['input_sha256']==s['source_sha256'],'input '+name)
        require(load(d/'result.json')==t,'per-cell trace result '+name)
        oldrows=counter(b['trace_rows'],DF)
        newrows=counter(t['trace_rows'],DF)
        mapped=Counter()
        for k,n in oldrows.items():
            dest=dm.get(k[:2])
            require(dest is not None,'unmapped old derived site '+str(k[:2]))
            mapped[dest+k[2:]]+=n
        require(mapped==newrows,'derived residual '+name)
        require(b['split_rows']==t['split_rows'] and b['late_rows']==t['late_rows'],'split/late drift '+name)
        require((b['scalar_rows'] is None)==(t['scalar_rows'] is None),'scalar domain '+name)
        if b['scalar_rows'] is not None:
            require(counter(b['scalar_rows'],SF)==counter(t['scalar_rows'],SF),'scalar residual '+name)
            for x in t['scalar_rows']:
                scalar_sites.add((x['caller'],x['site']))
            totals['scalar_cells']+=1
            totals['scalar_events']+=sum(x['count'] for x in t['scalar_rows'])
        totals['derived_events']+=sum(newrows.values())
        totals['split_events']+=sum(x[-1] for x in t['split_rows'])
        totals['late_events']+=sum(x[-1] for x in t['late_rows'])
        rows.append(dict(cell=name,trace_log_sha256=t['trace_log_sha256'],
                         assembly_sha256=t['assembly_sha256'],
                         derived_events=sum(newrows.values()),
                         scalar_events=None if t['scalar_rows'] is None else sum(x['count'] for x in t['scalar_rows']),
                         split_events=sum(x[-1] for x in t['split_rows']),
                         late_events=sum(x[-1] for x in t['late_rows'])))
    require(len(rows)==844 and totals['scalar_cells']==320,'completed grid')
    # For exact scalar site identities, also verify the condition text
    # against both bound source files. A generated goto label is not
    # the identity of the predicate call.
    orc=old_recog.read_text().split('\n')
    nrc=recog.read_text().split('\n')
    scalar=[]
    for caller,site in sorted(scalar_sites):
        file,line=site.split(':')
        line=int(line)
        x,y=(ol,nl) if file=='pdp10.c' else (orc,nrc)
        require(file in ('pdp10.c','insn-recog.c'),'unexpected scalar file')
        require(x[line-1]==y[line-1] and 'pdp10_scalar_mem_p' in x[line-1],'scalar site text')
        scalar.append(dict(caller=caller,site=site,condition=x[line-1]))
    report=dict(schema='gcc-pdp6-producer-rebind-final-v290',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),trace_report_sha256=sha(a.trace_report),
                changed_trace_report_sha256=sha(changed),late_report_sha256=LATE,
                unchanged_cells=844,changed_cells=80,producer_cells=924,scalar_observer_cells=376,
                unchanged_totals=dict(totals),derived_maps=maps,scalar_sites=scalar,rows=rows,
                remaining_historical_producer_cells=0,remaining_historical_scalar_cells=0,
                historical_observer_rebind_complete=True,source_complete=False,deployment_ready=False,
                cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 924 producer / 376 scalar cells;',dict(totals),'scalar sites',len(scalar))


if __name__=='__main__':main()
