#!/usr/bin/env python3
"""Recompile the qualified corpus; replay only changed guest images.

All retained results are resolved to their original execution artifacts.
The versioned parent chain is checked before accepting an identity.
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
REG = ROOT / 'tests/semantic/regression'
V = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C, O, sha, require, L, guest = (V[k] for k in ('C', 'O', 'sha', 'require', 'L', 'guest'))
# Newest first; the last entry has actual executions for every retained row.
CHAIN = (
    ('v202a', 'PACKED-SCALAR', 'V202A'),
    ('v201a', 'PACKED-SYMBOL', 'V201A'),
    ('v200b', 'PACKED-SPLIT', 'V200B'),
    ('v199b', 'PACKED-DI', 'V199B'),
    ('v198b', 'PACKED-PAIR-ACCESS', 'V198B'),
    ('v197b', 'PACKED-SF', 'V197B'),
    ('v196a', 'PACKED-VOLATILE-PAIR', 'V196A'),
)
EXTRA = 'PDP6-GCC-EXISTING-PACKED-PAIRS-20261206-V198B.json'
CHANGED = ('expr.c',)
NEW = ('gcc-pdp6-packed-wide-field-v203.c',
       'gcc-pdp6-packed-wide-grid-v203.c',
       'gcc-pdp6-packed-wide-transactions-v203.c',
       'gcc-wide-bitfield-words-v60b.c',
       'gcc-wide-bitfield-static-v60b.c')
ARTIFACTS = (('oracle.c', 'input_sha256'), ('oracle.s', 'assembly_sha256'),
             ('oracle.dobj', 'object_sha256'), ('guest.dxr', 'image_sha256'),
             ('guest.map', 'map_sha256'), ('aap.log', 'aap_log_sha256'),
             ('simh.log', 'simh_log_sha256'))


def key(r):
    return tuple(r[k] for k in ('bits', 'arch', 'opt', 'fixture'))


def read(path):
    return json.loads(path.read_text())


def reconcile_userland(root, prior, sources, backup, prefix):
    """Prove the unrelated EDCORE-only Makefile delta and query libgcc."""
    name = 'DAIMOS/userland/Makefile'
    current = root/name
    old = backup/'before-v203-userland-Makefile'
    require(sha(old) == prior['source_sha256'][name], 'old Makefile identity')
    text = current.read_text()
    edits = (
        ('\t$(wildcard $(PROJECT_ROOT)/userland/edcore/*.h) \\\n', ''),
        (' $(USERLAND_BUILD)/check/edcore/edcore_s6.s $(USERLAND_BUILD)/check/edcore/edcore_a7.s',''),
        ('dsh/dsh.c edcore/edcore_s6.c', 'dsh/dsh.c'),
        ('$(USERLAND_BUILD)/check/edcore/edcore_s6.s $(USERLAND_BUILD)/check/edcore/edcore_a7.s: edcore/edcore.h edcore/edcore_packed_v1.inc\n\n',''),
        ('$(filter %/dsh/dsh.dobj %/edcore/edcore_s6.dobj,$(DSH_C_OBJS)): edcore/edcore.h edcore/edcore_packed_v1.inc\n',''),
    )
    for before, after in edits:
        require(text.count(before)==1, 'EDCORE edit identity')
        text=text.replace(before,after)
    require(text==old.read_text(), 'unreviewed userland Makefile delta')
    gcc=prefix/'bin/pdp10-dec-none-gcc'
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','MAKEFLAGS','MFLAGS'):
        env.pop(n,None)
    rows=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            flags=['-std=gnu99','-Os','-march='+arch,'-mlong-long-%dbit'%bits]
            archive=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            path=lib/archive
            actual=subprocess.check_output([gcc,*flags,'-print-libgcc-file-name'],env=env,text=True).strip()
            require(Path(actual).resolve()==path.resolve(),'driver archive selection')
            recipe="__gcc_v203_check:\n\t@printf '%s\\n' '$(GCC_LINK_LIB)'\n"
            got=subprocess.check_output(['make','-s','--no-print-directory','-f','Makefile','-f','-',
                    '__gcc_v203_check','COMPILER=gcc','PDP10_GCC='+str(gcc),
                    'GCCFLAGS='+' '.join(flags)],input=recipe,cwd=current.parent,
                    env=env,text=True,timeout=30).strip()
            require(Path(got).resolve()==path.resolve(),'Makefile archive selection')
            require(sha(path)==prior['archive_sha256'][archive],'selected archive identity')
            rows.append(dict(arch=arch,bits=bits,archive=archive,sha256=sha(path)))
    sources[name]=sha(current)
    return dict(old_sha256=sha(old),new_sha256=sha(current),delta='EDCORE-only',
                selection=rows,boot_or_userland_build_qualified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'old-prefix', 'old-source-dir', 'work', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    for version, _, _ in CHAIN:
        p.add_argument('--' + version + '-work', type=Path, required=True)
    p.add_argument('--extra-work', type=Path, required=True)
    p.add_argument('--jobs', type=int, default=4)
    a = p.parse_args()
    root = ROOT.parent
    chain = []
    for version, stem, suffix in CHAIN:
        final = M / ('PDP6-GCC-%s-FINAL-20261206-%s.json' % (stem, suffix))
        reg = M / ('PDP6-GCC-%s-REGRESSION-20261206-%s.json' % (stem, suffix))
        f, h = read(final), read(reg)
        require(sha(reg) == f['manifests'][reg.name], 'regression identity')
        if chain:
            require(chain[-1]['final']['parent_sha256'] == sha(final)
                    and chain[-1]['reg']['historical_regression_sha256'] == sha(reg),
                    'parent chain identity')
        rows = {key(r): r for r in h['rows'] if r['version'] == 'candidate'}
        chain.append(dict(version=version, final=f, reg=h, final_hash=sha(final),
                          reg_hash=sha(reg), rows=rows,
                          work=getattr(a, version + '_work').resolve()))
    prior = chain[0]['final']
    require(len(chain[0]['rows']) == 716, 'historical domain')
    extra = read(M / EXTRA)
    require(sha(M / EXTRA) == chain[4]['final']['manifests'][EXTRA],
            'additional pair regression identity')
    require(extra['cc1_sha256'] == chain[4]['final']['driver_selection']['cc1'],
            'additional compiler identity')
    for item in chain:
        require(item['final']['tools_sha256'] == prior['tools_sha256']
                and item['final']['archive_sha256'] == prior['archive_sha256'],
                'ancestor tools/archive identity')
    require(extra['tools_sha256'] == prior['tools_sha256']
            and extra['archive_sha256'] == prior['archive_sha256'], 'extra identities')
    extra_rows = {key(r): r for r in extra['rows']}
    require(len(extra_rows) == 32, 'extra domain')
    sources = dict(prior['source_sha256'])
    integration = reconcile_userland(root, prior, sources, a.old_source_dir, a.prefix.resolve())
    changed = {}
    for n in CHANGED:
        rel = 'pdp10-gcc/gcc/' + n
        require(sha(a.old_source_dir / ('before-v203-' + n)) == sources[rel],
                'old source identity ' + n)
        changed[rel] = sources[rel]
        sources[rel] = sha(root / rel)
    sources[str(Path(__file__).resolve().relative_to(root))] = sha(Path(__file__))
    generator=ROOT/'tools/gen-packed-wide-field-v203.py'
    subprocess.run(['python3',generator,'--check'],check=True)
    for fixture in (*[REG/n for n in NEW],generator):
        sources[str(fixture.resolve().relative_to(root))]=sha(fixture)
    for n, h in sources.items():
        require(sha(root / n) == h, 'source drift ' + n)
    prefix, old = a.prefix.resolve(), a.old_prefix.resolve()
    lib = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2'
    bin = prefix / 'bin'
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for n in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(n, None)
    cc1 = lib / 'cc1'
    compiler = sha(cc1)
    require(sha(old / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1') == prior['driver_selection']['cc1'],
            'old compiler identity')
    require(Path(subprocess.check_output([bin / 'pdp10-dec-none-gcc',
                '-print-prog-name=cc1'], env=env, text=True).strip()).resolve()
            == cc1.resolve(), 'driver compiler identity')
    require(compiler != prior['driver_selection']['cc1'], 'unchanged compiler')
    for n, h in prior['tools_sha256'].items():
        require(sha(bin / n) == h == sha(old / 'bin' / n), 'tool drift ' + n)
    arcs = {}
    for n, h in prior['archive_sha256'].items():
        require(sha(lib / n) == h == sha(old / 'lib/gcc-lib/pdp10-dec-none/3.2' / n),
                'archive drift ' + n)
        arcs[n] = O['archive'](lib / n)
    include = set()
    for name in ('PDP6-GCC-AC0-PACKED-20261205-V186.json',
                 'PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json',
                 'PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        include.update(key(r) for r in read(M / name)['rows'])
    require(len(include) == 148, 'historical include domain')
    w = a.work.resolve()
    w.mkdir()
    crt, abort = w / 'crt.dobj', w / 'abort.dobj'
    for obj, src in ((crt, C['CRT']), (abort, ROOT / 'support/abort-v1.s')):
        L['run']([bin / 'das', '-F', '-C', '-O', obj, src],
                 w / (obj.stem + '.log'), env)
        require(sha(obj) == sha(chain[0]['work'] / obj.name), 'startup object drift')

    def same_artifacts(left, right):
        for _, field in ARTIFACTS:
            require(left[field] == right[field], 'ancestor artifact mismatch ' + field)
        require(left['selected'] == right['selected'], 'archive selection drift')

    def origin(k, name):
        for i, item in enumerate(chain):
            row = item['rows'][k]
            d = item['work'] / name
            for filename, field in ARTIFACTS[:2]:
                require(sha(d / filename) == row[field], 'historical compilation drift')
            if i == len(chain) - 1 or row['evidence'] != 'retained-identical-assembly':
                return item['version'], d, row
            require(i + 1 < len(chain), 'missing retained ancestor')
            require(row['parent_row_sha256'] == chain[i+1]['reg_hash'],
                    'retained parent manifest')
            if k not in chain[i+1]['rows']:
                require(item['version'] == 'v199b' and k in extra_rows,
                        'missing ancestor row')
                same_artifacts(row, extra_rows[k])
                return 'v198b-extra', a.extra_work / name.removeprefix('candidate-'), extra_rows[k]
            same_artifacts(row, chain[i+1]['rows'][k])
        raise ValueError('unresolved origin')

    def task(job):
        k, previous = job
        bits, arch, opt, name = k
        d = w / ('candidate-%d-%s-%s-%s' % (bits, arch, opt, Path(name).stem))
        d.mkdir()
        f, asm, obj = d / 'oracle.c', d / 'oracle.s', d / 'oracle.dobj'
        src = (REG / name).read_text()
        if 'fail_id' not in src:
            src += '\nint fail_id;\n'
        f.write_text(src, encoding='ascii')
        cmd = [bin / 'pdp10-dec-none-gcc', '-march=' + arch,
               '-mlong-long-%dbit' % bits, '-std=c99', '-' + opt,
               '-fno-builtin', '-fno-common', '-ffreestanding',
               '-I', ROOT / 'support/gcc', '-I', ROOT / 'support/common']
        if k in include:
            cmd += ['-I', ROOT / 'support/include']
        cmd += ['-S', f.name, '-o', asm.name]
        with (d / 'compile.log').open('wb') as log:
            subprocess.run(list(map(str, cmd)), cwd=d, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=60)
        row = dict(version='candidate', bits=bits, arch=arch, opt=opt, fixture=name,
                   expected=[0, 0], input_sha256=sha(f), assembly_sha256=sha(asm))
        if previous is not None:
            require(row['input_sha256'] == previous['input_sha256'], 'input drift')
            ver, artifact, original = origin(k, d.name)
            require(previous.get('artifact_origin', ver) == ver, 'recorded artifact origin')
            same_artifacts(previous, original)
            for filename, field in ARTIFACTS:
                require(sha(artifact / filename) == previous[field],
                        'historical artifact drift ' + str(artifact / filename))
            if row['assembly_sha256'] == previous['assembly_sha256']:
                row.update({field: previous[field] for _, field in ARTIFACTS[2:]})
                row.update(selected=previous['selected'], evidence='retained-identical-assembly',
                           parent_row_sha256=chain[0]['reg_hash'], artifact_origin=ver)
                return row
        raw = 'raw72/' if bits == 72 else ''
        libc = raw + 'freestanding/libp10c-v2.a'
        libgcc = ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a'
        L['run']([bin / 'das', '-F', '-C', '-O', obj, asm], d / 'assemble.log', env)
        L['run']([bin / 'dlink', '--integer-abi=%d' % bits, '-b', '1000',
                  '-o', d / 'guest.dxr', '-M', d / 'guest.map',
                  crt, obj, abort, lib / libc, lib / libgcc], d / 'link.log', env)
        addr, link = C['replay']([crt, obj, abort],
                                {n: arcs[n] for n in (libc, libgcc)}, d, (), False)
        logs = guest(bin, d, addr, env, (0, 0), False)
        row.update(object_sha256=sha(obj), **link, **logs,
                   artifact_origin='v203a', evidence='changed-execution' if previous else 'new-execution')
        print('PASS changed', d.name, flush=True)
        return row

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows = list(pool.map(task, [((b,arch,opt,name),None) for name in NEW
                    for b in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]))
        rows += list(pool.map(task, chain[0]['rows'].items()))
    for n, h in sources.items():
        require(sha(root / n) == h, 'publication drift ' + n)
    require(sha(cc1) == compiler, 'compiler drift')
    retained = sum(r['evidence'] == 'retained-identical-assembly' for r in rows)
    report = dict(schema='gcc-pdp6-packed-wide-v203a',
                  parent_sha256=chain[0]['final_hash'],
                  historical_regression_sha256=chain[0]['reg_hash'],
                  runtime_baseline_sha256=chain[-1]['final_hash'],
                  ancestor_manifests=[dict(version=x['version'], final=x['final_hash'],
                                           regression=x['reg_hash']) for x in chain],
                  source_sha256=sources, changed_source_baseline=changed,
                  userland_makefile_reconciliation=integration,
                  cc1_sha256={'candidate': compiler, 'old': prior['driver_selection']['cc1']},
                  tools_sha256=prior['tools_sha256'], archive_sha256=prior['archive_sha256'],
                  rows=rows, retained_configurations=retained,
                  new_guest_runs=2*(len(rows)-retained),
                  source_complete=False, deployment_ready=False)
    with a.output.open('x', encoding='ascii') as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write('\n')
    print('PASS', retained, 'retained configurations;', report['new_guest_runs'], 'fresh guest runs')


if __name__ == '__main__':
    main()
