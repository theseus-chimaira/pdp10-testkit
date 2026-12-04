#!/usr/bin/env python3
"""Revalidate Type 166 observed reachability and every declared UNSPEC.

The review is source-bound, not a proof of all possible instructions.
A report can pass the bounded audit without passing the deployment gate.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

import importlib.util
spec = importlib.util.spec_from_file_location('audit_v7', Path(__file__).with_name('audit-pdp6-gcc-price-forms-v7.py'))
v7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v7)
REVIEW = v7.v1.DATA / 'PDP6-GCC-REACHABILITY-20261204-V10.json'


def audit(root, run, libgcc, libc, review_path):
    review = json.loads(review_path.read_text(encoding='ascii'))
    md = root/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    declared = set(re.findall(r'\(((?:V)?UNSPEC_[A-Z0-9_]+)\s+(?:;[^\n]*\n\s*)?\d+\)', md.read_text()))
    ledger = review['exceptional_rtl']
    v7.require(declared == set(ledger), 'missing or stale exceptional RTL review')
    v7.require(all(row['status'] in ('bounded','context','excluded','unused') and row['detail'] for row in ledger.values()), 'invalid exceptional RTL review')
    table = v7.inventory_tool.mnemonic_table(root/'das/das.c')
    inv = v7.inventory_tool.collect(root,table,run)
    result = v7.v6.audit(inv,root,review_path)
    cov = v7.coverage.audit([run],v7.coverage.load_analyzer(Path(os.environ['PDP10_PREFIX'])/'bin/p10perf'))
    v7.require(not cov['errors'] and set(cov['processors'])=={'pdp6'},'incomplete execution evidence')
    row = cov['processors']['pdp6']
    v7.require(not row['unpriced'] and row['cells']==row['complete_cells']==inv['generated_assembly_files'],'incomplete pricing/run inventory')
    sampled,forms,_ = v7.v1.evidence()
    v7.require(not result['eligible_unsampled_opcodes'] and not result['ordinary_missing'] and not result['special_sample_only_count'],'incomplete fixed-form evidence')
    v7.require(not set(row['opcodes'])-sampled,'unsampled executed numeric opcode')
    v7.require(not set(review['assembler_review']['known_rewrite_opcodes_octal'])-sampled,'unsampled known assembler rewrite')
    counts,_ = v7.v6.v5.v4.v3.v2.special_evidence()
    extra = {}
    for op in sorted(set(row['opcodes'])-set(result['eligible'].values())):
        required = [(op,loc,ea) for loc in v7.v1.ordinary_operands(op) for ea in v7.v1.ADDRESS]
        if required:
            v7.require(all(forms.get(k) for k in required),'missing observed ordinary numeric form: '+op)
            extra[op] = {'fixed_forms':len(required),'samples':sum(len(forms[k]) for k in required)}
        else:
            v7.require(counts[int(op,8)]>0,'missing observed special domain: '+op)
            extra[op] = {'special_formula_samples':counts[int(op,8)]}
    result.update(schema='pdp6-gcc-price-form-audit-v8', exceptional_rtl=ledger,
                  cost_consumers=review['cost_consumers'], assembler_review=review['assembler_review'],
                  observed=row, observed_extra_numeric_domains=extra,
                  runtime=v7.runtime_audit(run,libgcc,libc,sampled,row['cells']),
                  source_inventory=inv, bounded_audit_pass=True, deployment_ready=False)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run-dir',required=True,type=Path)
    ap.add_argument('--libgcc',required=True,type=Path)
    ap.add_argument('--libc',required=True,type=Path)
    ap.add_argument('--git-root',type=Path,default=Path.home()/'git',
                    help='reviewed source tree (use the exact host DAS revision, not pending native edits)')
    ap.add_argument('--review',type=Path,default=REVIEW)
    ap.add_argument('--json',required=True,type=Path)
    ap.add_argument('--report-only',action='store_true')
    args=ap.parse_args()
    try:
        r=audit(args.git_root,args.run_dir,args.libgcc,args.libc,args.review)
        with args.json.open('x',encoding='ascii') as out:
            json.dump(r,out,indent=2,sort_keys=True);out.write('\n')
    except (OSError,ValueError,KeyError,IndexError) as exc:
        ap.exit(2,str(exc)+'\n')
    print('Exceptional RTL: %d declarations reviewed'%len(r['exceptional_rtl']))
    print('Ordinary fixed forms: %d/%d; special formula cases: %d'%(r['ordinary_sampled'],r['ordinary_form_count'],r['special_formula_count']))
    row=r['observed'];print('Observed: %d cells, %d intervals, %d opcodes; zero unpriced'%(row['cells'],row['intervals'],len(row['opcodes'])))
    print('Observed extra numeric domains:',r['observed_extra_numeric_domains'])
    print('Exact link map/image replay: %d cells'%r['runtime']['cells'])
    for key,a in r['runtime']['archives'].items():
        print('%s: %d/%d members linked'%(key,a['linked_members'],a['members']))
    print('Bounded audit: PASS; deployment gate: NOT READY')
    return 0 if args.report_only else 1


if __name__=='__main__':
    sys.exit(main())
