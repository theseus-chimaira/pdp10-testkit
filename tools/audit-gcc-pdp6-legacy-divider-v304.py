#!/usr/bin/env python3
"""Replay the complete legacy divider oracle with the canonical return ABI.

Use the actual native71 archive and independently reconstruct its link.
Keep the historical v59m source and compare all non-result-check lines.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
ANCHOR = '30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'work', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir()
    require(sha(PARENT)==ANCHOR, 'parent')
    parent = json.loads(PARENT.read_text())
    lib = args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==parent['cc1_sha256'], 'compiler')
    prior = ROOT/'misc/compat/test-gcc-wide-divider-v59m.py'
    active = ROOT/'misc/compat/test-gcc-wide-divider-v304.py'
    # Evaluate the old generator without invoking its execution driver.
    source = prior.read_text()
    start = source.index('    rng = random.Random(59013)')
    end = source.index('    with tempfile.TemporaryDirectory', start)
    old = runpy.run_path(str(prior))
    exec('def original_oracle():\n'+source[start:end]+
         "    return '\\n'.join(lines)+'\\n', count\n", old)
    old_text, old_count = old['original_oracle']()
    text, count = runpy.run_path(str(active))['oracle']()
    require(count==old_count==300, 'vector population')
    old_lines, new_lines = old_text.splitlines(), text.splitlines()
    require(len(old_lines)==len(new_lines), 'oracle extent')
    changes = []
    for i, (x, y) in enumerate(zip(old_lines, new_lines), 1):
        if x==y:
            continue
        require(x.startswith('\tcame 2,[0') and y.startswith('\tcame 2,[0'),
                'non-result oracle change')
        before, after = int(x.split('[')[1][:-1], 8), int(y.split('[')[1][:-1], 8)
        require(not before & (1<<35) and after==before|(1<<35), 'canonical bit')
        changes.append(i)
    require(changes, 'no corrected checks')
    (args.work/'old-v59m.s').write_text(old_text)
    (args.work/'canonical-v304.s').write_text(text)
    V = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
    O, C, L, guest = V['O'], V['C'], V['L'], V['guest']
    env = dict(os.environ, PDP10_PREFIX=str(args.prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6',
                'DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    results = []
    for arch in ('base','pdp6'):
        key = 'libgcc.a' if arch=='base' else 'pdp6/libgcc.a'
        archive = lib/key
        require(sha(archive)==parent['archive_replacement'][arch]['new_sha256'],
                'archive identity')
        for mode, expected in (('canonical',(0,0)),):
            d = args.work/(arch+'-'+mode)
            d.mkdir()
            src = d/'oracle.s'
            src.write_text(text)
            objs = []
            for i, f in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj = d/('%d.dobj'%i)
                L['run']([args.prefix/'bin/das','-c','-o',obj,f],d/('%d-as.log'%i),env)
                objs.append(obj)
            L['run']([args.prefix/'bin/dlink','--integer-abi=71','-b','1000',
                      '-o',d/'guest.dxr','-M',d/'guest.map',*objs,archive],d/'link.log',env)
            addr, link = C['replay'](objs,{key:O['archive'](archive)},d,
                                    ('__udivdi3','__umoddi3','__divdi3','__moddi3'),False)
            logs = guest(args.prefix/'bin',d,addr,env,expected,False)
            results.append(dict(arch=arch,mode=mode,calls=count,status='PASS',
                                source_sha256=sha(src),objects=[sha(o) for o in objs],
                                archive_sha256=sha(archive),**link,**logs))
    report = dict(schema='gcc-pdp6-legacy-divider-v304',parent_sha256=ANCHOR,
                  cc1_sha256=sha(lib/'cc1'),script_sha256=sha(__file__),
                  original_script_sha256=sha(prior),active_script_sha256=sha(active),
                  changed_result_lines=changes,original_calls=count,
                  guest_groups=len(results),model_runs=2*len(results),
                  positive_calls=2*sum(r['calls'] for r in results),rows=results,
                  source_complete=False,deployment_ready=False)
    with args.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2)
        out.write('\n')
    print('PASS',count,'legacy calls per group;',len(changes),'corrected result checks;',
          report['positive_calls'],'positive calls')


if __name__=='__main__':
    main()
