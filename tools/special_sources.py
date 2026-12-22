"""Source generation contract for standalone tests; never dispatch test oracles.

A root opts in with '# sources-only: supported' and must honor
P10TK_SOURCES_ONLY_DIR before any assembly, linking or guest execution.
Unadapted roots are reported as skipped and are never launched.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / 'workdir/special-sources-current'
MARKER = '# sources-only: supported'
SUITE_GROUPS = {
    'verify': ('verify', 'compat', 'validation'),
    'compat': ('compat',),
    'validation': ('validation',),
    'hardware-reference': ('hardware-reference',),
    'kcc-regression': ('kcc-regression',),
    'kcc-host': ('kcc-host',),
    'kcc-all': ('kcc-regression', 'kcc-host'),
    'gcc-bare-libgcc': ('gcc-bare-libgcc',),
    'pdp10-tools': ('tools',),
    'das-fast': ('das',), 'das': ('das',), 'das-native': ('das',),
}


def generation_inputs(env):
    """Fingerprint repository inputs and compiler installations once per export."""
    inputs = []
    for tree in ('tests', 'support', 'misc', 'tools'):
        for path in sorted((ROOT / tree).rglob('*')):
            if path.suffix in ('.c', '.h', '.s', '.sh', '.py') and path.is_file():
                stat = path.stat()
                inputs.append((str(path.relative_to(ROOT)), stat.st_size, stat.st_mtime_ns))
    prefix = Path(env.get('PDP10_PREFIX', '/nonexistent'))
    for name in ('kcc', 'kcc10', 'pdp10-kcc', 'pdp10-dec-none-gcc', 'pdp10-gcc'):
        path = prefix / 'bin' / name
        if path.is_file():
            stat = path.stat()
            inputs.append((str(path), stat.st_size, stat.st_mtime_ns))
    # Hash the environment rather than storing values that may be sensitive.
    encoded = json.dumps([inputs, dict(env)], sort_keys=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def assembly_digests(target):
    return {str(path.relative_to(target)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(target.rglob('*.s')) if path.is_file() and path.stat().st_size}


def load_generation(checkpoint, signature, row, output):
    try:
        state = json.loads(checkpoint.read_text())
        if state['version'] != 1 or state['signature'] != signature:
            return None
        result = state['result']
        if (result['id'] != row['id'] or result['path'] != row['path'] or
                result['status'] != 'generated'):
            return None
        target = Path(result['output']).resolve()
        if not target.is_relative_to(output) or target == output:
            return None
        if not all((target / name).is_file() and (target / name).stat().st_size
                   for name in ('command.json', 'generation.log')):
            return None
        artifacts = assembly_digests(target)
        if not artifacts or artifacts != state['artifacts'] or len(artifacts) != result['asm_count']:
            return None
        return result
    except (OSError, ValueError, TypeError, KeyError):
        return None


def save_generation(checkpoint, signature, result):
    state = dict(version=1, signature=signature, result=result,
                 artifacts=assembly_digests(Path(result['output'])))
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                         dir=checkpoint.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(state, stream, indent=2)
            stream.write('\n')
        temporary.replace(checkpoint)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def generate_sources(rows, out_dir=None, env=None, resume=False):
    """Run only opted-in generators and record artifacts, skips and failures."""
    output = Path(out_dir or DEFAULT_OUTPUT).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ if env is None else env)
    fingerprint = generation_inputs(environment)
    checkpoints = output / 'checkpoints'
    checkpoints.mkdir(exist_ok=True)
    reusable = {}
    signatures = {}
    # Invalidate all pending roots before launching any generator. A fresh
    # interrupted invocation cannot later reuse an old, unvisited success.
    for row in rows:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', row['id']):
            continue
        signature = hashlib.sha256((fingerprint + json.dumps(row, sort_keys=True)).encode()).hexdigest()
        signatures[row['id']] = signature
        checkpoint = checkpoints / (row['id'] + '.json')
        saved = load_generation(checkpoint, signature, row, output) if resume else None
        if saved:
            reusable[row['id']] = saved
        else:
            checkpoint.unlink(missing_ok=True)
    # Each invocation owns fresh files; old successful artifacts cannot mask
    # a failed generator. manifest.tsv always describes this invocation only.
    run_dir = Path(tempfile.mkdtemp(prefix='generation-', dir=output))
    results = []
    for row in rows:
        if row['id'] in reusable:
            results.append(reusable[row['id']])
            print('REUSE %s: %d assembler sources' %
                  (row['id'], reusable[row['id']]['asm_count']), flush=True)
            continue
        result = dict(id=row['id'], path=row['path'], status='skipped',
                      asm_count=0, output='', detail='source generation unsupported',
                      scope=row.get('source_project', ''))
        path = (ROOT / row['path']).resolve()
        try:
            if not path.is_relative_to(ROOT) or not path.is_file():
                raise ValueError('invalid registered test path')
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', row['id']):
                raise ValueError('invalid registered test ID')
            if MARKER in path.read_text().splitlines()[:8]:
                if row['runner'] not in ('sh', 'python3'):
                    raise ValueError('invalid registered runner')
                timeout = int(row['timeout'])
                if timeout <= 0:
                    raise ValueError('nonpositive registered timeout')
                target = run_dir / row['id']
                target.mkdir()
                result['output'] = str(target)
                scoped = dict(environment,
                              P10TK_SOURCES_ONLY_DIR=str(target))
                command = [row['runner']]
                if row['runner'] == 'sh':
                    command.append('-x')
                command.append(str(path))
                (target / 'command.json').write_text(json.dumps({
                    'cwd': str(ROOT), 'argv': command,
                    'sources_only_directory': str(target)}, indent=2) + '\n')
                with (target / 'generation.log').open('w') as log:
                    completed = subprocess.run(command, cwd=ROOT,
                                               env=scoped, stdout=log,
                                               stderr=subprocess.STDOUT,
                                               timeout=timeout, check=False)
                if completed.returncode:
                    raise ValueError('generator exited %d; see generation.log' %
                                     completed.returncode)
                artifacts = list(target.rglob('*.s'))
                if not artifacts or any(p.stat().st_size == 0 for p in artifacts):
                    raise ValueError('generator produced missing or empty assembly')
                result.update(status='generated', asm_count=len(artifacts), detail='')
                save_generation(checkpoints / (row['id'] + '.json'),
                                signatures[row['id']], result)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            result.update(status='failed', detail=str(error))
        results.append(result)
        print('%s %s%s' % (result['status'].upper(), row['id'],
                          ': ' + result['detail'] if result['detail'] else
                          ': %d assembler sources' % result['asm_count']), flush=True)
    manifest = output / 'manifest.tsv'
    with manifest.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, delimiter='\t', fieldnames=(
            'id', 'path', 'status', 'asm_count', 'output', 'detail', 'scope'))
        writer.writeheader()
        writer.writerows(results)
    counts = {state: sum(r['status'] == state for r in results)
              for state in ('generated', 'skipped', 'failed')}
    print('sources-only: %(generated)d generated, %(skipped)d skipped, '
          '%(failed)d failed' % counts, flush=True)
    print('manifest: %s' % manifest, flush=True)
    return 1 if counts['failed'] else (0 if counts['generated'] else 2)


def misc_sources_cli(argv, rows, env):
    parser = argparse.ArgumentParser(description='Generate standalone-test assembly only.')
    parser.add_argument('suite', nargs='?', default='verify')
    parser.add_argument('test_id', nargs='?')
    parser.add_argument('--sources-only', action='store_true', required=True)
    parser.add_argument('--out-dir', default=None)
    parser.add_argument('--manual', action='store_true')
    args = parser.parse_args(argv)
    if args.suite == 'run-id':
        selected = [r for r in rows if r['id'] == args.test_id]
        if len(selected) != 1:
            parser.error('unknown or duplicate registered test ID: ' + str(args.test_id))
        row = selected[0]
        if row['enabled'] not in ('yes', 'manual'):
            parser.error('test is not enabled: ' + args.test_id)
        if row['enabled'] == 'manual' and not args.manual:
            parser.error('manual test requires explicit --manual: ' + args.test_id)
        if row['id'].startswith(('native-toolchain-', 'native-kcc-')):
            parser.error('native DAIMOS tests are deferred')
    else:
        if args.test_id or args.manual:
            parser.error('TEST_ID and --manual require run-id')
        if args.suite == 'kcc-semantic':
            command = [str(ROOT / 'run-tests.sh'), '--sources-only', '--kind', 'semantic']
            if args.out_dir:
                command += ['--out-dir', args.out_dir]
            return subprocess.call(command, cwd=ROOT, env=env)
        if args.suite not in SUITE_GROUPS:
            parser.error('unsupported sources-only suite: ' + args.suite)
        selected = [r for r in rows if r['group'] in SUITE_GROUPS[args.suite]
                    and r['enabled'] == 'yes']
        profiles = {'das-fast': {'fast'}, 'das': {'fast', 'full'},
                    'das-native': {'native'}}.get(args.suite)
        if profiles is not None:
            selected = [r for r in selected if r['profile'] in profiles]
    return generate_sources(selected, args.out_dir, env)
