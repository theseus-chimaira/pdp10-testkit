#!/usr/bin/env python3
"""Qualify direct ordinary word AC aliases with the isolated timing model."""
import argparse
import csv
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
sha,require=V['sha'],V['require']
MODEL=ROOT/'tools/derive-pdp6-word-price-v1.py'
OPS=(0o210,0o214,0o400,0o450,0o460,0o474,0o510,0o514,0o550,0o554,0o560,0o570,0o574)
SOURCE=ROOT/'misc/compat/test-aap-price-word-alias-v208.c'


def value(k):
    if k<37:return (1<<k)-1
    if k<74:return ((1<<36)-1)^((1<<(k-37))-1)
    return (0o123456654321,0o765432123456,0o525252123456,0o252521654321)[k-74]


def check(rows,model):
    expected={(op,ac,k) for op in OPS for ac in range(16) for k in range(78)}
    covered=set()
    for r in rows:
        op=int(r['opcode_octal'],8)
        ac,k=divmod(int(r['parameter']),78)
        key=(op,ac,k)
        require(key in expected and r['form']=='word-alias'
                and r['control_transfer']=='0','missing, duplicate or invalid probe key')
        expected.remove(key)
        a=value(k)
        require(int(r['ticks'])==model['word_ticks'](op,ac,a,a,[(ac,None,False)]),
                'alias timing mismatch '+str(key))
        covered.add((op,ac))
    require(not expected,'incomplete alias domain')
    return covered


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('emitted','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    emitted=json.loads(a.emitted.read_text())
    require(emitted['parent_sha256']==sha(PARENT) and
            emitted['cc1_sha256']==prior['driver_selection']['cc1'],'compiler lineage')
    root=ROOT.parent
    for n,h in emitted['source_sha256'].items():require(sha(root/n)==h,'source drift '+n)
    for n,h in emitted['timing_manifest_sha256'].items():require(sha(ROOT/'manifests'/n)==h,'sample drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['status']=='context-alias']
    require(len(forms)==45 and {int(f[0],8) for f in forms}==set(OPS),'alias domain')
    require(all(f[2:6]==[0,0,'ac','operand-ac'] and not f[6] for f in forms),'alias address class')
    cpu=root/'pdp6'
    inputs=[SOURCE,ROOT/'misc/compat/test-aap-price-operands-v1.c',
            ROOT/'misc/compat/test-aap-price-control-v1.c',
            MODEL,ROOT/'tools/derive-pdp6-ea-price-v1.py',
            ROOT/'tools/derive-pdp6-transfer-price-v1.py',
            cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.relative_to(root)):sha(n) for n in inputs}
    cc=Path(shutil.which('cc')).resolve()
    a.work.mkdir();exe=a.work/'alias-v208';data=a.work/'alias-v208.tsv';log=a.work/'alias-v208.log'
    cmd=[cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
         '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',
         cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe]
    subprocess.run(cmd,check=True)
    with data.open('xb') as out,log.open('xb') as err:
        subprocess.run([exe],stdout=out,stderr=err,check=True,timeout=120)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    model=runpy.run_path(str(MODEL))
    covered=check(rows,model)
    require(all((int(f[0],8),f[1]) in covered for f in forms),'emitted alias coverage')
    bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    for label,control in (('missing',rows[:-1]),('duplicate',rows+[rows[0]]),
                          ('wrong-tick',[bad]+rows[1:])):
        try:check(control,model)
        except ValueError:pass
        else:raise ValueError('negative control accepted '+label)
    for n,h in sources.items():require(sha(root/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-word-alias-price-v208',parent_sha256=sha(PARENT),
                cc1_sha256=emitted['cc1_sha256'],emitted_sha256=sha(a.emitted),
                source_sha256=sources,script_sha256=sha(Path(__file__)),
                host_cc_sha256=sha(cc),probe_sha256=sha(exe),samples_sha256=sha(data),
                log_sha256=sha(log),opcodes=['%03o'%op for op in OPS],
                accumulators=16,operand_patterns=78,samples=len(rows),forms=forms,
                negative_controls=['missing','duplicate','wrong-tick'],
                physical_hardware_claim=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'isolated aliases;',len(forms),'encoded forms; three negative controls')


if __name__=='__main__':main()
