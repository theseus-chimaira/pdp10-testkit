#!/usr/bin/env python3
"""Compare recognized standalone store RTL with nominal Type 166 prices.

Synthetic RTL probes are recognition/cost checks, not reachability proof.
Only direct symbolic word/scalar slots and plain nonzero-index word
addresses are given a numerical reference price. Ambiguous metadata
and volatile forms are recorded separately.
"""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'manifests/PDP6-GCC-SCALAR-DOMAIN-REBASE-20261205-V173.json'
C = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-compat-v169.py'))
sha, require = C['sha'], C['require']
W = runpy.run_path(str(ROOT / 'tools/derive-pdp6-word-price-v1.py'))
word_ticks = W['word_ticks']


def units(ticks):
    return (4 * ticks + 4350) // 4351


def probe(cc1, d, arch, opt, bits, audit):
    if not audit:
        d.mkdir()
    flags = '-march=%s -%s -mlong-long-%dbit' % (arch, opt, bits)
    script = """set pagination off
set confirm off
break pdp10_speed_cost_v6
run -quiet %s probe.c -o probe.s
disable 1
set $sym = gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $idx = gen_rtx_REG(SImode,3)
set $frame = gen_rtx_REG(SImode,14)
set $ac0 = gen_rtx_REG(SImode,0)
set $ptr = gen_rtx_MEM(SImode,$idx)
set $tiny = gen_rtx_CONST_INT(VOIDmode,3)
""" % flags
    cases = {}
    for mode in ('QI', 'HI', 'SI', 'SF'):
        script += 'set $r%s = gen_rtx_REG(%smode,2)\n' % (mode, mode)
    for mode in ('QI', 'HI', 'SI', 'SF'):
        for address, addr in (('symbol', '$sym'), ('index', '$idx'),
                              ('frame', '$frame'), ('indirect', '$ptr'),
                              ('ac0', '$ac0'), ('tiny', '$tiny')):
            for attr in ('scalar', 'plain', 'volatile'):
                name = '%s_%s_%s' % (mode, address, attr)
                script += 'set $m = gen_rtx_MEM(%smode,%s)\n' % (mode, addr)
                script += 'call set_mem_align($m,%d)\n' % (
                    36 if mode in ('SI','SF') else 9 if mode=='QI' else 18)
                if attr != 'plain':
                    script += 'set $m->frame_related=1\n'
                if attr == 'volatile':
                    script += 'set $m->volatil=1\n'
                script += 'set $s = gen_rtx_fmt_ee(SET,VOIDmode,$m,$r%s)\n' % mode
                script += ('printf "ROW %s %%d %%d %%d %%d\\n", '
                           'pdp10_scalar_mem_p($m),recog($s,0,0),'
                           'pdp10_speed_cost_v6($s,SET),'
                           'pdp10_combine_pattern_ticks_v8($s,1)\n') % name
                # Only a plain direct symbol scalar slot is unambiguously
                # the respective scalar MD template. Index residency is
                # unknown in general; do not treat it as proven core.
                op = None
                if address == 'symbol' and attr == 'scalar':
                    op = {'QI':0o202,'HI':0o542,'SI':0o202,'SF':0o202}[mode]
                if address == 'symbol' and attr == 'plain' and mode in ('SI','SF'):
                    op = 0o202
                cases[name] = op
    for ext, op in (('ZERO_EXTEND',0o552),('SIGN_EXTEND',0o562)):
        name = ext.lower()+'_hi_si'
        script += ('set $m = gen_rtx_MEM(SImode,$sym)\ncall set_mem_align($m,36)\n'
                   'set $e = gen_rtx_fmt_e(%s,SImode,$rHI)\n'
                   'set $s = gen_rtx_fmt_ee(SET,VOIDmode,$m,$e)\n'
                   'printf "ROW %s %%d %%d %%d %%d\\n", pdp10_scalar_mem_p($m),'
                   'recog($s,0,0),pdp10_speed_cost_v6($s,SET),'
                   'pdp10_combine_pattern_ticks_v8($s,1)\n') % (ext,name)
        cases[name] = op
    script += 'quit\n'
    f=d/'probe.gdb';src=d/'probe.c';log=d/'gdb.log'
    if not audit:
        f.write_text(script,encoding='ascii')
        src.write_text('int q(int a,int b) { return a/b; }\n',encoding='ascii')
        p=subprocess.run(['gdb','-nx','-batch','-x',str(f),str(cc1)],
                         cwd=d,capture_output=True,text=True,timeout=90)
        log.write_text(p.stdout+p.stderr,encoding='utf-8')
        require(p.returncode==0,'gdb failed '+str(d))
    require(f.read_text()==script,'probe drift')
    got=re.findall(r'^ROW (\w+) (-?\d+) (-?\d+) (-?\d+) (-?\d+)$',log.read_text(),re.M)
    require(len(got)==len(cases) and {r[0] for r in got}==set(cases),'probe domain')
    active=arch=='pdp6' and opt=='O2'
    rows=[]
    for name,pred,recog,speed,combine in got:
        pred,recog,speed,combine=map(int,(pred,recog,speed,combine))
        op=cases[name]
        ref=None if op is None else word_ticks(op,2,0,0,[(0o1200,None,False)])
        if not active:
            require(speed==combine==-1,'profile leak')
        status='metadata-only'
        if active and ref is not None:
            if recog<0:status='unrecognized'
            elif speed<0:status='fallback'
            elif speed!=units(ref):status='different-price'
            else:status='matched'
        rows.append(dict(name=name,scalar=pred,recognition=recog,
            speed_units=speed,combine_ticks=combine,opcode=None if op is None else '%03o'%op,
            reference_ticks=ref,reference_units=None if ref is None else units(ref),
            status=status))
    return dict(arch=arch,opt=opt,bits=bits,rows=rows,script_sha256=sha(f))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    p.add_argument('--old-source',type=Path,required=True)
    p.add_argument('--old-report',type=Path,required=True)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    changed='pdp10-gcc/gcc/config/pdp10/pdp10.c'
    require(sha(a.old_source)==prior['source_sha256'][changed],'old source drift')
    for k,h in prior['source_sha256'].items():
        if k!=changed:require(sha(root/k)==h,'source drift '+k)
    require(sha(root/changed)=='6f42ebe99aaa1d192bd8ad7716f3298b284f4d6d24cbf27de5b4d9c5e22a4118','candidate source drift')
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)=='a9c1d89e081a50ce6f45b506fe3bf63166bf096128ba3c22b40d458415a38adb','cc1 drift')
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    old_count=W['check_old']()
    extended_count=W['check_extended'](W['MANIFEST'])
    profiles=[(arch,opt,bits) for arch,opt in
              (('pdp6','O2'),('pdp6','Os'),('base','O2')) for bits in (71,72)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(lambda x:probe(cc1,w/('%s-%s-%d'%x),*x,a.audit),profiles))
    old=json.loads(a.old_report.read_text())
    require(old['parent_sha256']==sha(PARENT) and
            old['cc1_sha256']==prior['driver_selection']['cc1'],'old probe identity')
    positive={'QI_symbol_scalar','HI_symbol_scalar','zero_extend_hi_si'}
    changed_rows=[]
    for before,after in zip(old['rows'],rows):
        require((before['arch'],before['opt'],before['bits'])==
                (after['arch'],after['opt'],after['bits']),'profile mismatch')
        for x,y in zip(before['rows'],after['rows']):
            if after['arch']=='pdp6' and after['opt']=='O2' and x['name'] in positive:
                require(x['status']=='fallback' and y['status']=='matched'
                        and y['combine_ticks']==y['reference_ticks'],'missing explicit price')
                require(all(x[k]==y[k] for k in x if k not in ('status','speed_units','combine_ticks')),
                        'changed recognition')
                changed_rows.append(y['name'])
            else:require(x==y,'unexpected price or recognition change '+x['name'])
    require(len(changed_rows)==6,'positive probe count')
    sources=dict(prior['source_sha256']);sources[changed]=sha(root/changed)
    for f in (Path(__file__),ROOT/'tools/derive-pdp6-word-price-v1.py',
              ROOT/'tools/derive-pdp6-ea-price-v1.py',
              ROOT/'tools/derive-pdp6-transfer-price-v1.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    report=dict(schema='gcc-pdp6-scalar-price-v174a',old_report_sha256=sha(a.old_report),changed_rows=changed_rows,
        parent_sha256=sha(PARENT),source_sha256=sources,
        tools_sha256=prior['tools_sha256'],cc1_sha256=sha(cc1),
        word_price_samples=old_count+extended_count,rows=rows,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    for r in rows:
        print(r['arch'],r['opt'],r['bits'],len(r['rows']))
        if r['arch']=='pdp6' and r['opt']=='O2':
            for c in r['rows']:
                if c['reference_ticks'] is not None:print(c)
if __name__=='__main__':main()
