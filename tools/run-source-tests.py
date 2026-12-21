#!/usr/bin/env python3
"""Compile project C sources and export misc/special assembly without execution."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import fnmatch
from functools import lru_cache
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CPUS = ('pdp6', 'ka10', 'ki10', 'ks10')
OPTS = {'kcc': {'opt': (), 'noopt': ('-n',)},
        'gcc': {'o0': ('-O0',), 'o1': ('-O1',),
                'o2': ('-O2',), 'os': ('-Os',)}}
PROJECTS = ('kcc', 'das', 'pdp10-tools', 'DAIMOS')
EXPORT_PROJECTS = ('misc', 'special')
SHARED_HEADERS = ('stdio.h', 'time.h', 'sys/types.h', 'sys/stat.h', 'sys/file.h')
FIELDS = ('project', 'source', 'compiler', 'cpu', 'opt', 'status', 'returncode',
          'assembly', 'log', 'command')


def selection(value, choices):
    values = set(choices) if value == 'all' else set(value.split(','))
    if not values or values - set(choices):
        raise ValueError('invalid selection %r; choose all or %s' %
                         (value, ','.join(choices)))
    return [choice for choice in choices if choice in values]


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('must be positive')
    return number


def discover(repos, projects, sources):
    result = []
    excluded = 0
    with (ROOT / 'manifests/source-project-policy.tsv').open(encoding='utf-8', newline='') as stream:
        policy = list(csv.DictReader(stream, delimiter='\t'))
    if not policy or any(row.get('action') not in ('include', 'exclude') for row in policy):
        raise ValueError('invalid project source policy')
    for project in projects:
        directory = repos / project
        if project == 'pdp10-tools' and not directory.exists():
            directory = repos / 'daimos-tools'
        # Git's inventory excludes ignored build trees and generated files.
        names = subprocess.check_output(
            ['git', '-C', str(directory), 'ls-files', '-z', '--', '*.c'])
        found = 0
        for name in sorted(os.fsdecode(names).split('\0')):
            if not name:
                continue
            key = project + '/' + name
            if sources and key not in sources:
                continue
            rule = next((row for row in policy if row['project'] == project
                         and fnmatch.fnmatchcase(name, row['pattern'])), None)
            if rule is None:
                raise ValueError('source has no reviewed target/host policy: ' + key)
            if rule['action'] == 'exclude':
                if key in sources:
                    raise ValueError('host-only source excluded: ' + key)
                excluded += 1
                continue
            path = directory / name
            if not path.is_file():
                raise ValueError('tracked C source is missing: ' + str(path))
            result.append((project, name, path))
            found += 1
        if not found and not sources and not any(os.fsdecode(names).split('\0')):
            raise ValueError('no tracked C sources in ' + str(directory))
    missing = set(sources) - {p + '/' + n for p, n, _ in result}
    if missing:
        raise ValueError('unknown source(s): ' + ', '.join(sorted(missing)))
    if excluded:
        print('Excluded %d host-only project C sources' % excluded, file=sys.stderr)
    return result


def discover_exports(projects, sources):
    with (ROOT / 'SPECIAL_TESTS.tsv').open(encoding='utf-8', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    selected = []
    for row in rows:
        if (row['enabled'] not in ('yes', 'manual') or
                row['id'].startswith(('native-toolchain-', 'native-kcc-'))):
            continue
        scope = 'special' if row['enabled'] == 'manual' else 'misc'
        if scope in projects and (not sources or scope + '/' + row['id'] in sources):
            selected.append(dict(row, source_project=scope))
    keys = [(row['source_project'], row['id']) for row in selected]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate standalone test registration')
    missing = set(sources) - {scope + '/' + name for scope, name in keys}
    if missing:
        raise ValueError('unknown source(s): ' + ', '.join(sorted(missing)))
    return selected


def prepare_shared_headers(repos, prefix, out_dir):
    """Share existing library declarations without importing KCC's type headers."""
    shared = out_dir / 'shared-include'
    shared.mkdir(parents=True, exist_ok=True)
    roots = (prefix / 'lib/kcc/include', repos / 'kcc/self/include')
    for name in SHARED_HEADERS:
        source = next((root / name for root in roots if (root / name).is_file()), None)
        link = shared / name
        if source is None:
            link.unlink(missing_ok=True)
            continue
        source = source.resolve()
        if link.is_symlink() and link.resolve() == source:
            continue
        link.parent.mkdir(parents=True, exist_ok=True)
        temporary = link.with_name('.' + link.name + '.tmp')
        try:
            temporary.symlink_to(source)
            temporary.replace(link)
        finally:
            temporary.unlink(missing_ok=True)


@lru_cache(maxsize=None)
def native_source_options(project, name, repos):
    """Recorded native build personalities; options are argv values, never shell."""
    with (ROOT / 'manifests/source-native-options.json').open(encoding='utf-8') as stream:
        rules = json.load(stream)
    definitions = {}
    other = []
    for row in rules:
        if row['project'] != project or not fnmatch.fnmatchcase(name, row['pattern']):
            continue
        for option in row['options']:
            if '@DAIMOS_VERSION@' in option:
                version = (repos / 'DAIMOS/VERSION').read_text().strip()
                if not version or any(c not in '0123456789.' for c in version):
                    raise ValueError('invalid DAIMOS/VERSION for source generation')
                option = option.replace('@DAIMOS_VERSION@', version)
            if option.startswith('-D'):
                definitions[option.partition('=')[0]] = option
            else:
                other.append(option)
    return tuple(definitions.values()) + tuple(other)


def source_flags(project, name, path, repos, prefix, compiler, shared):
    daimos = repos / 'DAIMOS'
    includes = [shared, path.parent]
    flags = list(native_source_options(project, name, repos))
    if project == 'kcc':
        flags += ['-DHOST_DAIMOS=1', '-DHOST_UNIX=0']
        includes += [repos / 'kcc']
    if project == 'das' and name in ('das.c', 'das_native_stage.c'):
        flags += ['-DDAS_NATIVE=1', '-DDAS_NATIVE_STAGE=0']
    if project == 'pdp10-tools' and name in ('ovlpack-core.c', 'ovlhash.c', 'native/ovlpack_io.c'):
        flags += ['-DOVLPACK_NATIVE=1']
        includes += [daimos / 'userland/toolchain']
    if project == 'DAIMOS' and name.startswith('userland/dsh/'):
        includes += [repos / 'das']
    # Match the native build's shared kernel/libc header search paths.
    includes += [daimos / 'system/kernel' / part for part in
                 ('boot', 'core', 'drivers', 'fs', 'ipc', 'mm', 'modules',
                  'proc', 'storage')]
    includes += [daimos / 'userland/libc', daimos / 'userland/exec',
                 repos / 'daimos-tools', repos / 'pdp10-tools']
    # Keep compiler header contracts separate, as in run-tests.py. In
    # particular, KCC's self headers contain host fallbacks unsuitable
    # for PDP-10 GCC (including CHAR_BIT=8 in limits.h).
    includes += [ROOT / 'support' / compiler, ROOT / 'support/common',
                 ROOT / 'support/include']
    variable = 'KCC_INCLUDE_DIR' if compiler == 'kcc' else 'GCC_INCLUDE_DIR'
    installed = prefix / ('lib/kcc/include' if compiler == 'kcc'
                          else 'pdp10-dec-none/include')
    override = os.environ.get(variable)
    includes += [Path(override).expanduser().resolve() if override else installed]
    return flags + ['-I' + str(p) for p in includes if p.is_dir()]


def cell_directory(out_dir, cell):
    project, name, _, compiler, cpu, opt = cell
    return out_dir / project / name / compiler / cpu / opt


def compile_command(cell, args, bins, prefix):
    project, name, source, compiler, cpu, opt = cell
    directory = cell_directory(args.out_dir, cell)
    shared = args.out_dir / 'shared-include'
    flags = source_flags(project, name, source, args.repos_root, prefix, compiler, shared)
    if compiler == 'kcc':
        cmd = [str(bins[compiler]), '-S', '-Pgnu99', '-m=gas', '-v=nostats',
               '-x=' + cpu, *OPTS[compiler][opt], *flags, '-R=unit', str(source)]
    else:
        cmd = [str(bins[compiler]), '-S', '-std=gnu99', '-march=' + cpu,
               *OPTS[compiler][opt], *flags, str(source), '-o', 'unit.s']
    headers = {}
    for name in SHARED_HEADERS:
        path = shared / name
        if path.is_file():
            stat = path.stat()
            headers[name] = dict(path=str(path.resolve()), size=stat.st_size,
                                 mtime_ns=stat.st_mtime_ns)
    return {'cwd': str(directory), 'argv': cmd, 'shared_headers': headers}


def save_checkpoint(directory, row):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory,
                                         prefix='.status-', suffix='.tmp',
                                         delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(row, stream, indent=2)
            stream.write('\n')
        temporary.replace(directory / 'status.json')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def import_legacy_results(out_dir):
    """Seed missing checkpoints from complete successful pre-resume records."""
    report = out_dir / 'results.tsv'
    if not report.is_file():
        return 0
    imported = 0
    with report.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            if (set(row) != set(FIELDS) or any(value is None for value in row.values())
                    or row['status'] != 'pass' or str(row['returncode']) != '0'):
                continue
            name = Path(row['source'])
            if (row['project'] not in PROJECTS or row['compiler'] not in OPTS
                    or row['cpu'] not in CPUS or row['opt'] not in OPTS[row['compiler']]
                    or name.is_absolute() or '..' in name.parts):
                continue
            directory = out_dir / row['project'] / name / row['compiler'] / row['cpu'] / row['opt']
            if not directory.resolve().is_relative_to(out_dir.resolve()):
                continue
            if (directory / 'status.json').exists():
                continue
            artifacts = {'assembly': directory / 'unit.s',
                         'log': directory / 'compile.log',
                         'command': directory / 'command.json'}
            if not all(row[key] == str(path.relative_to(out_dir)) and path.is_file()
                       and path.stat().st_size for key, path in artifacts.items()):
                continue
            try:
                command = json.loads(artifacts['command'].read_text())
            except (OSError, ValueError):
                continue
            if (not isinstance(command, dict) or command.get('cwd') != str(directory)
                    or not isinstance(command.get('argv'), list)):
                continue
            save_checkpoint(directory, row)
            imported += 1
    return imported


def reusable_result(cell, args, bins, prefix):
    directory = cell_directory(args.out_dir, cell)
    try:
        row = json.loads((directory / 'status.json').read_text())
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            return None
        project, name, source, compiler, cpu, opt = cell
        if [row[key] for key in ('project', 'source', 'compiler', 'cpu', 'opt')] != [
                project, name, compiler, cpu, opt]:
            return None
        if row['status'] != 'pass' or str(row['returncode']) != '0':
            return None
        for key, filename in (('assembly', 'unit.s'), ('log', 'compile.log'),
                              ('command', 'command.json')):
            path = directory / filename
            if row[key] != str(path.relative_to(args.out_dir)) or not path.stat().st_size:
                return None
        command = json.loads((directory / 'command.json').read_text())
        if command != compile_command(cell, args, bins, prefix):
            return None
        stamp = (directory / 'unit.s').stat().st_mtime_ns
        if source.stat().st_mtime_ns > stamp or bins[compiler].stat().st_mtime_ns > stamp:
            return None
        return row
    except (OSError, ValueError, TypeError, KeyError):
        return None


def compile_cell(cell, args, bins, prefix):
    project, name, source, compiler, cpu, opt = cell
    directory = cell_directory(args.out_dir, cell)
    directory.mkdir(parents=True, exist_ok=True)
    assembly = directory / 'unit.s'
    log = directory / 'compile.log'
    command = directory / 'command.json'
    # Invalidate the previous pass before touching artifacts or invoking a child.
    (directory / 'status.json').unlink(missing_ok=True)
    assembly.unlink(missing_ok=True)
    invocation = compile_command(cell, args, bins, prefix)
    cmd = invocation['argv']
    command.write_text(json.dumps(invocation, indent=2) + '\n')
    with log.open('w') as stream:
        stream.write('$ ' + shlex.join(cmd) + '\n')
        stream.flush()
        try:
            rc = subprocess.run(cmd, cwd=directory, stdout=stream, stderr=stream,
                                timeout=args.timeout).returncode
            status = ('pass' if assembly.is_file() and assembly.stat().st_size
                      else 'missing-assembly') if rc == 0 else 'fail'
        except subprocess.TimeoutExpired:
            rc, status = 124, 'timeout'
        except OSError as error:
            stream.write(str(error) + '\n')
            rc, status = 127, 'error'
    if status != 'pass':
        assembly.unlink(missing_ok=True)
    relative = lambda p: str(p.relative_to(args.out_dir))
    row = dict(zip(FIELDS, (project, name, compiler, cpu, opt, status, rc,
                           relative(assembly), relative(log), relative(command))))
    save_checkpoint(directory, row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repos-root', type=Path, default=ROOT.parent,
                        help='parent of kcc, das, pdp10-tools (or daimos-tools), DAIMOS')
    parser.add_argument('--project', default='all',
                        help='all or comma-separated kcc,das,pdp10-tools,DAIMOS,misc,special')
    parser.add_argument('--compiler', default='all', help='all, kcc, gcc or kcc,gcc')
    parser.add_argument('--cpu', default='all', help='all or comma-separated pdp6,ka10,ki10,ks10')
    parser.add_argument('--opt', default='all', help='all or comma-separated opt,noopt,o0,o1,o2,os')
    parser.add_argument('--source', action='append', default=[],
                        help='PROJECT/path.c, misc/ID or special/ID; repeat to select inputs')
    parser.add_argument('--list-only', action='store_true')
    parser.add_argument('--resume', action='store_true',
                        help='reuse saved passes; retry failed, changed or unfinished cells')
    parser.add_argument('-j', '--jobs', type=positive, default=1)
    parser.add_argument('--timeout', type=positive, default=180, help='seconds per compilation')
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'workdir/source-compile-current')
    args = parser.parse_args()
    args.repos_root = args.repos_root.resolve()
    args.out_dir = args.out_dir.resolve()
    try:
        projects = selection(args.project, PROJECTS + EXPORT_PROJECTS)
        compilers = selection(args.compiler, OPTS)
        cpus = selection(args.cpu, CPUS)
        opts = selection(args.opt, tuple(o for values in OPTS.values() for o in values))
        project_names = [p for p in projects if p in PROJECTS]
        export_names = [p for p in projects if p in EXPORT_PROJECTS]
        project_sources = [s for s in args.source if s.split('/', 1)[0] not in EXPORT_PROJECTS]
        export_sources = [s for s in args.source if s.split('/', 1)[0] in EXPORT_PROJECTS]
        sources = (discover(args.repos_root, project_names, project_sources)
                   if not args.source or project_sources else [])
        exports = (discover_exports(export_names, export_sources)
                   if export_names and (not args.source or export_sources) else [])
        if export_sources and not export_names:
            raise ValueError('misc/special sources require their --project selection')
        cells = [(project, name, path, compiler, cpu, opt)
                 for project, name, path in sources for compiler in compilers
                 for cpu in cpus for opt in OPTS[compiler] if opt in opts]
        if not cells and not exports:
            raise ValueError('selection contains no compilation cells')
        if args.list_only:
            print('project\tsource\tcompiler\tcpu\topt')
            for project, name, _, compiler, cpu, opt in cells:
                print('\t'.join((project, name, compiler, cpu, opt)))
            for row in exports:
                print('\t'.join((row['source_project'], row['id'], 'export',
                                  row['profile'], 'declared')))
            print('%d sources; %d compilation cells' % (len(sources), len(cells)), file=sys.stderr)
            if exports:
                print('%d misc/special export roots (original declared profiles)' % len(exports),
                      file=sys.stderr)
            return 0
        if cells and not os.environ.get('PDP10_PREFIX'):
            raise ValueError('PDP10_PREFIX must be set')
        prefix = Path(os.environ.get('PDP10_PREFIX', '.')).resolve()
        candidates = {'kcc': ('kcc', 'kcc10', 'pdp10-kcc'),
                      'gcc': ('pdp10-dec-none-gcc', 'pdp10-gcc')}
        bins = {}
        for compiler in {cell[3] for cell in cells}:
            bins[compiler] = next((prefix / 'bin' / n for n in candidates[compiler]
                                   if os.access(prefix / 'bin' / n, os.X_OK)), None)
            if bins[compiler] is None:
                raise ValueError('missing %s compiler below %s/bin' % (compiler, prefix))
        args.out_dir.mkdir(parents=True, exist_ok=True)
        if cells:
            prepare_shared_headers(args.repos_root, prefix, args.out_dir)
        if args.resume:
            imported = import_legacy_results(args.out_dir)
            if imported:
                print('Imported %d legacy passing checkpoints' % imported, flush=True)
        reused = []
        pending = []
        for cell in cells:
            row = reusable_result(cell, args, bins, prefix) if args.resume else None
            if row is None:
                pending.append(cell)
            else:
                reused.append(row)
        counts = Counter()
        print('%d sources; %d compilation cells; output: %s' %
              (len(sources), len(cells), args.out_dir), flush=True)
        print('%d saved passes reused; %d cells to compile' %
              (len(reused), len(pending)), flush=True)
        with (args.out_dir / 'results.tsv').open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter='\t')
            writer.writeheader()
            for row in reused:
                writer.writerow(row)
                counts[row['status']] += 1
            stream.flush()
            # Clear queued checkpoints too: an interrupted fresh run must not
            # later resume stale passes for cells it had not reached yet.
            for cell in pending:
                (cell_directory(args.out_dir, cell) / 'status.json').unlink(missing_ok=True)
            with ThreadPoolExecutor(max_workers=args.jobs) as pool:
                futures = [pool.submit(compile_cell, cell, args, bins, prefix) for cell in pending]
                for future in as_completed(futures):
                    row = future.result()
                    writer.writerow(row)
                    stream.flush()
                    counts[row['status']] += 1
                    done = sum(counts.values())
                    if done % 100 == 0 or done == len(cells):
                        print('%d/%d: %s' % (done, len(cells), dict(counts)), flush=True)
        export_result = 0
        if exports:
            from special_sources import generate_sources
            print('Exporting %d misc/special roots with their declared compiler/CPU '
                  'profiles; compiler/cpu/opt filters apply to project C cells' % len(exports),
                  flush=True)
            export_result = generate_sources(exports, args.out_dir / 'standalone',
                                             resume=args.resume)
        return 1 if counts['pass'] != len(cells) else export_result
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(2, 'error: %s\n' % error)


if __name__ == '__main__':
    sys.exit(main())
