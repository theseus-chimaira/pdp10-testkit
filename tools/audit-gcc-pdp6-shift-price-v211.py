#!/usr/bin/env python3
"""Join emitted Type 166 shifts to the existing count/EA timing formula.

Use the exact emitted AC and X fields, all 512 signed count encodings
where possible, redundant middle bits, and independent result/flag probes.
The concurrent native DAS change is isolated from the retained host tools.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-CONTROL-PRICE-FINAL-20261206-V210.json'
OLD = M / 'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER = M / 'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE = ROOT / 'misc/compat/test-aap-price-shift-v211.c'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-address-price-v209.py'))
sha, require = V['sha'], V['require']
WORD, HALF = V['WORD'], V['HALF']
EA = ROOT / 'tools/derive-pdp6-ea-price-v1.py'
HIST = ROOT / 'tools/derive-gcc-pdp6-prices-v23.py'
# Do not rebind the native assembler to historical qualification.
DAS_DRIFT = {'das/das.c': '484597cb8f0970596019799fd8a26cad940ad3a6c2b6fba968318a78bcdff21f',
             'das/Makefile': 'c9d303cec013210e5e7698937c3d0f7a7b5b1efcd318de4c8a33b981efb3d014'}


def source_check(root, prior):
    for name, digest in prior['source_sha256'].items():
        require(sha(root/name) == DAS_DRIFT.get(name,digest), 'source drift '+name)


def cases(forms):
    patterns = (0, 1, WORD, 1 << 35, (1 << 35)-1, 0o123456654321,
                0o765432123456, 0o525252525252, 0o252525252525, 1 << 34)
    indices = (0, 1, WORD, 1 << 35, 0o777777000001,
               0o123456543210, 0o525252525252, HALF)
    middle = (0, 0o400, 0o125400, 0o377400)
    key = 0
    for code, ac, ind, x, loc, alias, rel in sorted(forms):
        op = int(code,8)
        require(not ind and not rel and op in (0o240,0o241,0o242,0o244,0o246), 'shift shape')
        require((loc == 'effective-unknown') == bool(x), 'index class')
        if x or loc == 'core':
            values = []
            for n in range(-256,256):
                k = n+256
                e = (0o400000 if n<0 else 0) | (n&255) | middle[k%4]
                if not x and e<16: e |= 0o400
                values.append((e,k%len(patterns)))
            # Additional representative signs and discarded-bit patterns
            # at count endpoints, zero and word/pair boundaries.
            for n in (-256,-72,-70,-36,-35,-1,0,1,35,36,70,72,255):
                for k in range(len(patterns)):
                    e = (0o400000 if n<0 else 0) | (n&255) | middle[k%4]
                    if not x and e<16: e |= 0o400
                    values.append((e,k))
        else:
            require(loc == 'ac', 'direct count class')
            values = [(e,k) for e in range(16) if (e==ac)==(alias=='operand-ac') for k in range(len(patterns))]
        for ea,k in values:
            a,b = patterns[k],patterns[(k+5)%len(patterns)]
            index = indices[(ea+k)%len(indices)] if x else 0
            if x == ac and x: index = a
            if op>=0o244 and x and x==((ac+1)&15): index=b
            y = (ea-index)&HALF
            yield (key,op,ac,x,y,ea,a,b,index,(ea+k)%16), [(y,index if x else None,False)]
            key += 1


def check(rows, expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']); want=remaining.pop(k,None)
        got=(int(r['opcode_octal'],8),int(r['ticks']))
        require(r['form']=='shift-v211' and r['control_transfer']=='0' and got==want,
                'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing samples: %d'%len(remaining))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output','das-old-source','das-old-makefile'):
        p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args(); root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-ADDRESS-PRICE-FINAL-20261206-V209.json'),'v210 lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v210 evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes())
    require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    source_check(root,prior)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['family']=='shift-count' and r['status']=='context-family']
    require(len(forms)==138 and len({tuple(f) for f in forms})==138,'shift inventory')
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    args.work.mkdir()
    # Verify both historical DAS inputs and the exact host-preprocessor
    # delta. The added Makefile target is native-only, noninstallable.
    require(sha(args.das_old_source)==prior['source_sha256']['das/das.c'],'old DAS source')
    require(sha(args.das_old_makefile)==prior['source_sha256']['das/Makefile'],'old DAS Makefile')
    make=(root/'das/Makefile').read_text(); original=args.das_old_makefile.read_text()
    start=make.index('# Non-installable monolithic reference for the overlay migration.')
    end=make.index('${NATIVE_BUILD_DIR}/das-driver-v1.s:',start)
    recovered=make[:start]+make[end:]
    help_line='\t@echo "  make native-single-reference-v1  build oversized, non-installable overlay reference"\n'
    require(recovered.count(help_line)==1 and recovered.replace(help_line,'')==original,'DAS make delta')
    old_i,new_i=[args.work/n for n in ('das-old-v211.i','das-new-v211.i')]
    for inp,out in ((args.das_old_source,old_i),(root/'das/das.c',new_i)):
        with out.open('xb') as f:subprocess.run([cc,'-DDAS_HOST','-E','-P',inp],stdout=f,check=True)
    before='''    else
        rc = output_begin(&output, o, c->entry, image_words,
                          c->loc[3], relmap, reloc_words);
'''
    after='''    else {
        rc = output_begin(&output, o, c->entry, image_words,
                          c->loc[3], relmap, reloc_words);
    }
'''
    s=old_i.read_text();require(s.count(before)==1 and s.replace(before,after)==new_i.read_text(),'DAS host preprocessed delta')
    # Compare stripped host binaries; the input filename in the ELF
    # symbol table otherwise differs. No production binary is replaced.
    objcopy=Path(shutil.which('objcopy')).resolve(); binaries=[]
    for i,inp in enumerate((old_i,new_i)):
        exe=args.work/('das-host-%d-v211'%i); stripped=args.work/('das-stripped-%d-v211'%i)
        subprocess.run([cc,'-O2','-x','c',inp,'-o',exe],check=True)
        subprocess.run([objcopy,'--strip-all',exe,stripped],check=True);binaries.append(stripped)
    require(sha(binaries[0])==sha(binaries[1]),'host executable delta')
    das=dict(old_source_sha256=prior['source_sha256']['das/das.c'],old_makefile_sha256=prior['source_sha256']['das/Makefile'],
             current_sha256=DAS_DRIFT,old_preprocessed_sha256=sha(old_i),new_preprocessed_sha256=sha(new_i),
             stripped_host_sha256=sha(binaries[0]),objcopy_sha256=sha(objcopy),native_requalification_pending=True)
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
            ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',EA,HIST,
            ROOT/'tools/derive-pdp6-transfer-price-v1.py',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    model=runpy.run_path(str(EA));hist=runpy.run_path(str(HIST))
    require(hist['generate']()==(root/'pdp10-gcc/gcc/config/pdp10/pdp6-prices-v23.h').read_text(),'historical generated prices')
    exe,vectors,data,log=[args.work/n for n in ('probe-v211','vectors-v211.txt','samples-v211.tsv','probe-v211.log')]
    expected={}
    with vectors.open('x',encoding='ascii') as out:
        for vector,steps in cases(forms):
            key,op,ac,x,y,ea,a,b,index,flags=vector
            resolved,t,_=model['address_ticks'](steps)
            require(resolved==ea,'EA reconstruction')
            n=(ea&255)-(256 if ea&0o400000 else 0)
            expected[key]=(op,t-3150+(5550 if op>=0o244 else 4650)+75*abs(n))
            out.write('%d %03o %d %d %06o %06o %012o %012o %012o %d\n'%vector)
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c',
                    '-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vectors.open('rb') as src,data.open('xb') as out,log.open('xb') as err:
        subprocess.run([exe],stdin=src,stdout=out,stderr=err,check=True,timeout=240)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    check(rows,expected)
    bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:])]
    for name,corrupted in controls:
        try:check(corrupted,expected)
        except ValueError:pass
        else:raise ValueError('negative control accepted: '+name)
    for name,h in sources.items():require(sha(root/name)==h,'probe source drift '+name)
    source_check(root,prior)
    report=dict(schema='gcc-pdp6-shift-price-v211',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                samples=len(rows),historical_samples=24576,negative_controls=[n for n,_ in controls],das_reconciliation=das,
                scope='executive, core code, one 16K core bank, fast ACs; actual direct/indexed emitted shapes, signed count, ignored middle bits, sticky overflow and preserved flags; no interrupts',
                source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms; 24576 historical samples')


if __name__=='__main__':main()
