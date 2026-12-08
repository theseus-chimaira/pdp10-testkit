#!/usr/bin/env python3
"""Replay the complete final-RTL annotation corpus on the v258 compiler.

Only anonymous MD source-line labels are normalized, after checking the
old and new generated code map. Instruction text, RTL UID, alternative
and emitted length must be byte-identical. This is a final-output
observation, not a proof of all internal optimizer decisions.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
ANCHOR='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,message):
    if not ok:
        raise ValueError(message)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('natural-work','old-annotated-work','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=1)
    a=ap.parse_args()
    require(sha(PARENT)==ANCHOR,'v258 anchor')
    p=load(PARENT)
    def bound(n):
        require(sha(M/n)==dict(p['manifest_sha256'],**p['manifests'])[n],'manifest '+n)
        return load(M/n)
    old=bound('PDP6-GCC-ANNOTATED-REBIND-20261207-V253.json')
    nat=bound('PDP6-GCC-SCALAR-PRECISION-NATURAL-20261207-V258.json')
    om=bound('PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    nm=bound('PDP6-GCC-MD-INVENTORY-20261207-V258.json')
    require(nat['cc1_sha256']==p['cc1_sha256']==nm['cc1_sha256'] and
            old['cc1_sha256']==om['cc1_sha256']==p['old_cc1_sha256'],'compiler binding')
    cc=Path(p['private_prefix'])/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==p['cc1_sha256'],'compiler identity')
    gen=lambda m:{g['code']:g['name'] for d in m['definitions']
                  for g in d.get('generated',[])}
    x,y=gen(om),gen(nm)
    require(set(x)==set(y) and len(x)==563,'generated codes')
    rename={x[k]:y[k] for k in x if x[k]!=y[k]}
    require(all(re.fullmatch(r'\*pdp10\.md:\d+',n)
                for n in list(rename)+list(rename.values())),
            'nonanonymous name change')
    require(len(rename)==sum(x[k]!=y[k] for k in x),'name ambiguity')
    forbid={x[7],x[9]}
    # The final.c annotation is "; UID<TAB>name[/alternative]<TAB>[length".
    pattern=re.compile(rb'(; \d+\t)(\*pdp10\.md:\d+)(?=(?:/\d+)?\t\[length = )')
    oldrows={r['cell']:r for r in old['rows']}
    require(len(oldrows)==len(nat['rows'])==924,'natural domain')
    w=a.work
    w.mkdir()

    def cell(r):
        n=r['cell'];before=oldrows[n]
        src=a.natural_work/n;dst=w/n;dst.mkdir()
        oldasm=a.old_annotated_work/n/'oracle.s'
        require(sha(oldasm)==before['assembly_sha256'],'old annotations '+n)
        require(sha(src/'oracle.c')==r['source_sha256']==before['source_sha256']
                and sha(src/'oracle.s')==r['assembly_sha256']==before['plain_sha256']
                and sha(src/'command.json')==r['command_sha256'],
                'current input '+n)
        cmd=load(src/'command.json')
        require(Path(cmd[0]).resolve()==cc.resolve(),'compiler command '+n)
        (dst/'oracle.c').write_bytes((src/'oracle.c').read_bytes())
        with (dst/'compile.log').open('xb') as f:
            subprocess.run(cmd+['-dp'],cwd=dst,stdout=f,
                           stderr=subprocess.STDOUT,check=True,timeout=90)
        data=oldasm.read_bytes()
        require(not any(re.search(rb'; \d+\t'+re.escape(f.encode('ascii'))+rb'(?:/\d+)?\t\[length = ',data) for f in forbid),'changed precision pattern observed '+n)
        count=0
        def replace(m):
            nonlocal count
            name=m.group(2).decode('ascii')
            require(name not in forbid,'repaired precision observed '+n)
            out=rename.get(name,name)
            count+=int(name!=out)
            return m.group(1)+out.encode('ascii')
        expected=pattern.sub(replace,data)
        actual=(dst/'oracle.s').read_bytes()
        require(actual==expected,'annotated assembly changed '+n)
        annotations=len(re.findall(rb'\[length = \d+\]',actual))
        require(annotations==before['annotation_count'],'annotation count '+n)
        return dict(cell=n,source_sha256=r['source_sha256'],
                    plain_sha256=r['assembly_sha256'],
                    old_annotation_sha256=before['assembly_sha256'],
                    assembly_sha256=sha(dst/'oracle.s'),
                    annotation_count=annotations,renamed_annotations=count)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        rows=list(ex.map(cell,nat['rows']))
    require(len(rows)==924 and sha(cc)==p['cc1_sha256'],'final identity')
    result=dict(schema='gcc-pdp6-annotated-rebind-v259',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,
                renamed_labels=rename,identical_after_label_normalization=924,
                annotation_count=sum(r['annotation_count'] for r in rows),
                renamed_annotations=sum(r['renamed_annotations'] for r in rows),
                repaired_precision_observed=0,source_complete=False,
                deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 924 annotated outputs;',result['annotation_count'],
          'annotations;',result['renamed_annotations'],'source-label renames')


if __name__=='__main__':main()
