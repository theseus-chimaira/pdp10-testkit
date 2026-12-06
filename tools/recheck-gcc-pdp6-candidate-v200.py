#!/usr/bin/env python3
"""Recheck a compiler candidate against a qualified G3/G4 baseline.

Reuse recorded build recipes and exact archive identities. Do not copy
old source-bound PASS labels onto a different compiler. A changed output
requires additional qualification rather than a relaxed identity test.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
BASE = M / 'PDP6-GCC-PACKED-VOLATILE-PAIR-FINAL-20261206-V196A.json'
PARENT = M / 'PDP6-GCC-PACKED-DI-FINAL-20261206-V199B.json'
MID2 = M / 'PDP6-GCC-PACKED-PAIR-ACCESS-FINAL-20261206-V198B.json'
MID = M / 'PDP6-GCC-PACKED-SF-FINAL-20261206-V197B.json'
PARENT_RECHECK = M / 'PDP6-GCC-PACKED-DI-RECHECK-20261206-V199B.json'
RUNTIME = M / 'PDP6-GCC-RUNTIME-BUILD-REBASE-20261206-V196A.json'
OBJECTS = M / 'PDP6-GCC-PACKED-VOLATILE-PAIR-REBASE-20261206-V196A.json'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-runtime-build-v196a.py'))
sha, require, run = V['sha'], V['require'], V['run']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'origin-build', 'candidate-build', 'old-build', 'old-md', 'semantic', 'work', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=8)
    a = p.parse_args()
    root = ROOT.parent
    prefix, origin, build, w = (x.resolve() for x in
        (a.prefix, a.origin_build, a.candidate_build, a.work))
    baseline = json.loads(BASE.read_text())
    sem = json.loads(a.semantic.read_text())
    old = json.loads(RUNTIME.read_text())
    objects = json.loads(OBJECTS.read_text())
    for f in (RUNTIME, OBJECTS):
        require(sha(f) == baseline['manifests'][f.name], 'parent identity ' + f.name)
    parent = json.loads(PARENT.read_text())
    require(parent['parent_sha256'] == sha(MID2)
            and json.loads(MID2.read_text())['parent_sha256'] == sha(MID)
            and json.loads(MID.read_text())['parent_sha256'] == sha(BASE),
            'runtime baseline chain mismatch')
    require(sha(PARENT_RECHECK) == parent['manifests'][PARENT_RECHECK.name],
            'previous recheck identity')
    require(sem['parent_sha256'] == sha(PARENT)
            and sem['runtime_baseline_sha256'] == sha(BASE), 'semantic parent mismatch')
    for name, h in sem['source_sha256'].items():
        require(sha(root / name) == h, 'source drift ' + name)
    for name, h in old['source_sha256'].items():
        current = sha(root / name)
        if current != h:
            require(baseline['source_sha256'].get(name) == h
                    and sem['source_sha256'].get(name) == current,
                    'unbound runtime input change ' + name)
    # Reconcile the three intended definition changes; no new code rows.
    md = root / 'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    parser = runpy.run_path(str(ROOT / 'tools/inventory-gcc-pdp6-md-v122.py'))['parse']
    old_defs, new_defs = parser(a.old_md.read_text()), parser(md.read_text())
    require(len(old_defs) == len(new_defs) == 568, 'MD definition count')
    require(sha(a.old_md) == sem['changed_source_baseline']['pdp10-gcc/gcc/config/pdp10/pdp10.md'],
            'old MD source identity')
    changes = [(str(x[0]), str(x[1])) for x,y in zip(old_defs,new_defs) if x != y]
    require(changes == [('define_expand','movsi'),('define_insn','*movsi_cache'),
                        ('define_insn','*movsi_nocache')], 'unexpected MD definition changes')
    generated = {}
    generators = {}
    for name, h in objects['generated'].items():
        require(sha(a.old_build / name) == h, 'old generated table drift ' + name)
        stem = name.split('.')[0].split('-')[1]
        gen = build / ('gen' + stem)
        require(sha(gen) == sha(a.old_build / gen.name), 'generator drift ' + gen.name)
        expected = subprocess.check_output([gen, md], cwd=build, timeout=60)
        require(expected == (build/name).read_bytes(), 'fresh generation mismatch ' + name)
        generated[name] = sha(build/name)
        generators[gen.name] = sha(gen)
    changed_tables = {n for n in generated if generated[n] != objects['generated'][n]}
    require(changed_tables == {'insn-emit.c','insn-output.c','insn-recog.c'},
            'unexpected changed generated tables')
    bin = prefix / 'bin'
    lib = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2'
    gcc = bin / 'pdp10-dec-none-gcc'
    env = dict(os.environ, PDP10_PREFIX=str(prefix), PATH=str(bin) + ':' + os.environ['PATH'],
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'),
               P10_CORE_GCC=str(gcc), P10_CORE_KCC=str(bin / 'kcc'),
               PDP10_DAS=str(bin / 'das'), PDP10_DARC=str(bin / 'darc'))
    for name in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(name, None)
    selected = {k: sha(Path(subprocess.check_output([gcc, '-print-prog-name=' + k],
                env=env, text=True).strip())) for k in ('cc1', 'as', 'dlink')}
    require(selected == dict(baseline['driver_selection'], cc1=sem['cc1_sha256']['candidate']),
            'driver identity')
    require(sha(build / 'cc1') == selected['cc1'], 'candidate build identity')
    require(sha(origin / 'cc1') == old['original_build']['cc1_sha256'], 'original build identity')
    require(sha(origin / 'libgcc.mk') == old['original_build']['makefile_sha256'], 'build recipe identity')
    for name, h in baseline['tools_sha256'].items():
        require(sha(bin / name) == h, 'tool drift ' + name)
    for name, h in baseline['archive_sha256'].items():
        require(sha(lib / name) == h, 'installed candidate archive drift ' + name)
    w.mkdir()
    common = root / 'kcc/runtime/libc'
    local = root / 'pdp10-gcc/gcc/config/pdp10/freestanding'
    native, raw = w / 'native', w / 'raw'
    native.mkdir(); raw.mkdir()
    recipes = [
        (common / 'build-core-v3.sh', [native]),
        (local / 'build-stdio-archive-v1.sh', [local, native / 'libp10stdio-v1.a', native / 'p10stdio-format-v1.s']),
        (local / 'build-stdio-archive-v2.sh', [common, native / 'libp10stdio-v2.a', native / 'libp10stdio-daimos-v1.a', native]),
        (local / 'build-stdio-archive-v3.sh', [common, native / 'libp10stdio-v3.a', native / 'p10stdio-format-v3.s']),
        (local / 'build-math-archive-v1.sh', [common, native]),
        (local / 'build-raw72-libc-v39.sh', [native, raw]),
        (local / 'build-raw72-optional-v46.sh', [common, raw])]
    for i, (script, args) in enumerate(recipes):
        run(['sh', script, *args], root, env, w / ('optional-%d.log' % i))
    hashes = {}
    def archive_identity(key, output):
        h = sha(output)
        require(h == old['archives'][key]['sha256'] == baseline['archive_sha256'][key],
                'changed archive ' + key)
        hashes[key] = h
    for folder, keys, lead in ((native, V['OPTIONAL'], ''), (raw, V['RAW'], 'raw72/')):
        for name in keys:
            archive_identity(lead + 'freestanding/' + name, folder / name)
    print('16 optional archives byte-identical', flush=True)
    libjobs = [(key, m) for key, entry in old['archives'].items()
               if 'freestanding/' not in key for m in entry['members']]
    require(len(libjobs) == 220, 'libgcc recipe domain')
    def member(job):
        key, m = job
        d = w / 'libgcc' / key / Path(m['member']).stem
        d.mkdir(parents=True)
        for name, h in m['dependencies'].items():
            kind, rel = name.split(':', 1)
            path = {'source': root, 'prefix': prefix, 'generated': origin}[kind] / rel
            require(sha(path) == h, 'build dependency drift ' + name)
        cmd = [gcc] + [x.replace('$GIT', str(root)).replace('$PREFIX', str(prefix)) for x in m['recipe']]
        output = d / 'member.dobj'
        run(cmd + ['-o', output], origin, env, d / 'compile.log')
        require(sha(output) == m['object_sha256'], 'changed member ' + key + ':' + m['member'])
        return key, output
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        compiled = list(pool.map(member, libjobs))
    for key in sorted({k for k, _ in compiled}):
        output = w / 'archives' / key
        output.parent.mkdir(parents=True, exist_ok=True)
        run([bin / 'darc', '-o', output, *[x for k, x in compiled if k == key]],
            root, env, output.with_suffix('.log'))
        archive_identity(key, output)
    require(len(hashes) == 20, 'archive coverage')
    print('220 libgcc members and four archives byte-identical', flush=True)
    def g3(row):
        x = row['configuration']
        d = w / 'g3' / ('%s-%s-%d-%s' % (Path(x['fixture']).stem, x['arch'], x['bits'], x['opt']))
        d.mkdir(parents=True)
        obj = d / 'candidate.dobj'
        cmd = [gcc, '-march=' + x['arch'], '-mlong-long-%dbit' % x['bits'], '-' + x['opt'],
               *['-I' + str(ROOT / 'support' / n) for n in ('gcc', 'common', 'include')],
               '-c', ROOT / 'tests/semantic/regression' / x['fixture'], '-o', obj]
        run(cmd, d, env, d / 'compile.log')
        require(sha(obj) == row['object_sha256'], 'changed G3 object ' + d.name)
        return dict(configuration=x, object_sha256=sha(obj))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows = list(pool.map(g3, objects['gcc_objects']))
    require(len(rows) == 72, 'G3 object coverage')
    for name, h in sem['source_sha256'].items():
        require(sha(root / name) == h, 'publication drift ' + name)
    result = dict(schema='gcc-pdp6-candidate-recheck-v200', baseline_sha256=sha(BASE),
                  parent_sha256=sha(PARENT),
                  semantic_sha256=sha(a.semantic), runtime_baseline_sha256=sha(RUNTIME),
                  object_baseline_sha256=sha(OBJECTS), script_sha256=sha(Path(__file__)),
                  driver_selection=selected, archive_sha256=hashes,
                  archive_members=sum(len(x['members']) for x in old['archives'].values()),
                  generated=generated, old_generated=objects['generated'],
                  generator_sha256=generators, changed_md_definitions=changes,
                  md_definition_count=len(new_defs), gcc_objects=rows,
                  source_complete=False, deployment_ready=False)
    with a.output.open('x', encoding='ascii') as f:
        json.dump(result, f, indent=2, sort_keys=True); f.write('\n')
    print('PASS 20 archives / 263 members, 72 G3 objects, six regenerated tables (three changed)', flush=True)


if __name__ == '__main__':
    main()
