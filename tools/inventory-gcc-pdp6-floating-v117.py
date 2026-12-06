#!/usr/bin/env python3
"""Supplement the historical PDP6 source-form ledger with F8 evidence.

Lexical source/assembly candidates are not a reachability proof. Numeric
opcode execution and archive extraction are separate evidence channels.
This inventory is deliberately not the Task G closure or deployment gate.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import os

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
inv=runpy.run_path(str(ROOT/'tools/inventory-p10perf-source-v2.py'))
price=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v1.py'))
v111=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-conversion-cost-v111.py'))


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--composed-dir',type=Path,required=True);ap.add_argument('--hooks-dir',type=Path,required=True);ap.add_argument('--git-root',type=Path,default=ROOT.parent);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
    root=args.git_root.resolve();d=args.composed_dir.resolve();h=args.hooks_dir.resolve();backend=root/'pdp10-gcc/gcc/config/pdp10'
    table=inv['mnemonic_table'](root/'das/das.c')
    sources=[backend/n for n in ('pdp10.c','pdp10.h','pdp10.md','libgcc1.s','none.h','t-none','t-pdp10','pdp10-cpu-names-v71.h','pdp10-166-df-addneg-v88.s','pdp10-166-df-muldiv-v86.s','pdp6-prices-native-v109.h','pdp6-prices-portable-v109.h','pdp6-inline-float-prices-v113.h')]
    sources+=sorted(backend.glob('pdp10-softdf*.c'))+[root/'pdp10-gcc/gcc'/n for n in ('real.c','fold-const.c','simplify-rtx.c','expr.c','gcc.c','mklibgcc.in')]+[root/'das/das.c']
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    files=sorted(d.glob('current-*/*.s'))
    files+=sorted(p for p in h.glob('*/natural-v116.s') if p.parent.name.startswith(('166-','base-')))
    assert files and all(p.is_file() for p in files)
    # Reuse the reviewed lexical collector with its ordinary run layout.
    with tempfile.TemporaryDirectory(prefix='gcc-pdp6-float-inventory-v117.',dir=tmp) as scratch:
        scratch=Path(scratch)
        for i,p in enumerate(files):
            dst=scratch/'cells'/('%04d'%i)/'asm';dst.mkdir(parents=True);(dst/p.name).symlink_to(p)
        lexical=inv['collect'](root,table,scratch)
    # Preserve exact representative assembler spelling and a conservative
    # lexical operand shape. Do not equate numeric syntax with core or AC
    # residency or infer the final opcode after DAS rewrites.
    forms={}
    for p in files:
        for line in p.read_text(encoding='ascii').splitlines():
            line=re.sub(r'^\s*(?:[^\s:]+:\s*)+', '', line).strip()
            m=re.match(r'^([A-Za-z][A-Za-z0-9]*)\b\s*(.*)',line)
            if not m or m[1].upper() not in table:continue
            op=m[1].upper();operand=m[2].split(';',1)[0].strip()
            shape=('literal' if '[' in operand else 'indirect' if '@' in operand else 'indexed' if '(' in operand else 'numeric' if re.fullmatch(r'[0-7+\-,\s]*',operand) else 'symbolic-or-other')
            row=forms.setdefault(op,{}).setdefault(shape,dict(count=0,example=operand));row['count']+=1
    composed=json.loads((d/'composed-v115.json').read_text());hooks=json.loads((h/'hooks-v116.json').read_text());assert composed['model']==v111['v42']['MODEL']
    current=[r for r in composed['rows'] if r['version']=='current'];assert len(current)==48 and len(hooks)==16
    observed=Counter();reports=sorted(d.glob('current-*/aap/guest.report.txt'));assert len(reports)==len(current)
    for p in reports:
        v111['profile'](p)
        for op,n,ticks in re.findall(r'^P10PERF_OP_V1 ([0-7]{3}) (\d+) (\d+)$',p.read_text(),re.M):observed[op]+=int(n)
    sampled,_,sample_hashes=price['evidence']()
    members={}
    for r in current:
        k='%s-%d'%(r['arch'],r['bits']);by_member=members.setdefault(k,{})
        for m in r['members']:
            name=','.join(m['exports']);row=by_member.setdefault(name,dict(text=m['text'],data=m['data'],bss=m['bss'],links=0));assert (row['text'],row['data'],row['bss'])==(m['text'],m['data'],m['bss']);row['links']+=1
    patterns={
        'DF_arithmetic':dict(status='bounded',source=['adddf3','subdf3','muldf3','divdf3','negdf2'],detail='Canonical D storage; native and portable selected statically; all five natural speed-hook forms observed. Sampled execution prices, not maximum latency bounds.'),
        'unsigned_narrow_float':dict(status='bounded',source=['floatunsqisf2','floatunshisf2','floatunsqidf2','floatunshidf2'],detail='Register QI/HI input; ANDI/TLO/FADRI, optional low-word MOVEI. Actual narrow unsigned source modes observed.'),
        'SF_widening':dict(status='bounded',source=['extendsfdf2'],detail='Register and guarded full-word memory; direct/indexed compilation and volatile fallback. Both positive natural source kinds observed.'),
        'DF_narrowing':dict(status='context',source=['truncdfsf2'],detail='Early libgcc call; measured separate archive and call-site costs, no fabricated inline price.'),
        'DF_integer_cast':dict(status='context',source=['fix_truncdfsi2'],detail='Defined C conversion domain; shared signed/unsigned 40-word member. Other integer and floating casts lower to calls.'),
        'DF_compare':dict(status='context',source=['cmpdf'],detail='Nonzero comparison uses libgcc; sign/zero cases can remain inline. SF compare model retained and naturally observed.'),
        'unsupported':dict(status='excluded',detail='G-format, later hardware DF forms, non-bare/new speed adapter, size mode, other CPU/tuning, unsupported operand shapes and noncanonical comparison/cast domain; not a new floating ABI.')}
    md=(backend/'pdp10.md').read_text()
    for r in patterns.values():
        r['source_lines']={name:md[:re.search(r'\(define_(?:insn|expand) "'+name+r'"',md).start()].count('\n')+1 for name in r.get('source',[])}
    hashes={str(p.relative_to(root)):digest(p) for p in sources}
    candidates={}
    for op,row in lexical['source_candidates'].items():
        selected={name:loc for name,loc in row['sources'].items() if name in hashes}
        if selected:candidates[op]=dict(opcode_octal=row['opcode_octal'],sources=selected)
    result=dict(schema='pdp6-gcc-floating-forms-v117',source_complete=False,deployment_ready=False,extends='PDP6-GCC-REACHABILITY-20261204-V11.json',model=composed['model'],source_sha256=hashes,review=patterns,source_candidates=candidates,generated_assembly_files=len(files),generated_lexical_forms=forms,observed_opcode_counts=dict(sorted(observed.items())),observed_without_historical_direct_sample=sorted(set(observed)-sampled),historical_sample_sha256=sample_hashes,archive_member_inventory=members,natural_traces=hooks,composed_configurations=len(current),scope='F8 floating extension only; lexical source and assembler spellings, exact linked archive inventory and numeric execution separately. Task G must review all remaining operand/address and assembler rewrite forms against current source.')
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='ascii')
    print('Source hashes',len(hashes),'lexical source mnemonics',len(candidates),'assembly files',len(files),'emitted mnemonics',len(forms),'numeric executed opcodes',len(observed),'missing historical direct samples',result['observed_without_historical_direct_sample'],flush=True)
    print('F8 extension generated; Task G source-complete coverage NOT ESTABLISHED',flush=True)

if __name__=='__main__':main()
