#!/usr/bin/env python3
"""Bind the completed v248 runtime, image and observer replays.

Reconstruct the static work queue from the immutable v241-v248 reports.
Do not promote retained static witnesses or unobserved main producer
traces to current evidence: those require a separate rebind.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = 'PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json'
PARENT_SHA = '2aeb1e720f256b39c3b801b5a7629e8896d14e3383f332e8cb36f5bcade2e629'
PREFIX_LIB = 'lib/gcc-lib/pdp10-dec-none/3.2'

REPORTS = (
    ('runtime', 'RUNTIME-RECHECK', 'recheck-gcc-pdp6-runtime'),
    ('floating', 'FLOATING-PLAIN', 'audit-gcc-pdp6-floating-plain'),
    ('index', 'INDEX-RETAINED', 'audit-gcc-pdp6-index-retained'),
    ('image-forms', 'IMAGE-FORMS', 'audit-gcc-pdp6-image-forms'),
    ('injections', 'INJECTION-REBIND', 'audit-gcc-pdp6-injection-rebind'),
    ('observer', 'OBSERVER-VERIFY', 'verify-gcc-pdp6-observer-rebind'),
    ('supplementary', 'SUPPLEMENTARY-PROVENANCE',
     'audit-gcc-pdp6-supplementary-provenance'),
)

# Each extension contributes distinct formerly unwitnessed paths.
EXTENSIONS = (
    (242, 'SPECIAL-CONTEXT', 'synthetic-special-printer-machine-context'),
    (243, 'SCALAR-MASK', 'synthetic-scalar-mask-printer-machine-context'),
    (244, 'FP-CONTEXT', 'synthetic-fp-printer-machine-context'),
    (245, 'CONTROL-STACK', 'synthetic-control-stack-printer-machine-context'),
    (246, 'COMPARE-SEQUENCE', 'synthetic-compare-sequence-guest-context'),
    (247, 'MINMAX-SEQUENCE', 'synthetic-minmax-sequence-guest-context'),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def manifest(tag, version):
    day = '20261207' if version >= 248 else '20261206'
    return 'PDP6-GCC-%s-%s-V%d.json' % (tag, day, version)


def compare_rows(new, old, identity, fields):
    """Check the complete domain and each semantic field, not aggregates."""
    a = {tuple(r[k] for k in identity): r for r in new}
    b = {tuple(r[k] for k in identity): r for r in old}
    require(len(a) == len(new) and len(b) == len(old) and
            set(a) == set(b), 'row domain: ' + str(identity))
    for key in a:
        for field in fields:
            require(a[key][field] == b[key][field],
                    'row change %s %s' % (key, field))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--hooks', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    w = args.work
    require(sha(M/PARENT) == PARENT_SHA, 'v248 anchor')
    p = load(M/PARENT)
    ancestry = {PARENT: PARENT_SHA}

    def bind_checkpoint(name, expected):
        require(sha(M/name) == expected, 'checkpoint ' + name)
        ancestry[name] = expected
        q = load(M/name)
        for n, h in q['manifests'].items():
            require(sha(M/n) == h, 'historical report ' + n)
            ancestry[n] = h
        return q

    # Walk the whole v241-v248 extension chain in reverse.
    prev = bind_checkpoint(PARENT, PARENT_SHA)
    for version, tag, status in reversed(EXTENSIONS):
        prev = bind_checkpoint(manifest(tag+'-FINAL', version),
                               prev['parent_sha256'])
    v241 = bind_checkpoint(manifest('REBIND-FINAL', 241),
                           prev['parent_sha256'])
    bind_checkpoint(manifest('DIV-LITERAL-FINAL', 240),
                    v241['parent_sha256'])

    prefix = Path(p['private_prefix'])
    build = Path(p['compiler_build'])
    ccsha = p['driver_selection']['cc1']
    lib = prefix/PREFIX_LIB
    require(sha(lib/'cc1') == sha(build/'cc1') == ccsha, 'compiler')
    for n, h in p['generated'].items():
        require(sha(build/n) == h, 'generated source ' + n)
    for n, h in p['tools_sha256'].items():
        if n != 'kcc':
            require(sha(prefix/'bin'/n) == h, 'tool ' + n)
    require(not (prefix/'bin/kcc').exists(), 'KCC isolation')
    for n, h in p['archive_sha256'].items():
        require(sha(lib/n) == h, 'archive ' + n)

    # Live sources may move in parallel, but their frozen dependencies
    # must continue to be verifiable. Do not equate live and frozen tools.
    drift = {}
    for n, h in p['source_sha256'].items():
        current = sha(ROOT.parent/n)
        if current == h:
            continue
        d = p['retained_source_drift'][n]
        require(d['retained_sha256'] == h, 'retained hash ' + n)
        if 'snapshot' in d:
            require(sha(d['snapshot']) == h, 'snapshot ' + n)
        else:
            repo, rel = n.split('/', 1)
            data = subprocess.check_output(
                ['git', '-C', ROOT.parent/repo, 'show', d['commit']+':'+rel])
            require(hashlib.sha256(data).hexdigest() == h, 'commit ' + n)
        drift[n] = dict(d, current_sha256=current)

    reports = {}
    report_hashes = {}
    scripts = {}
    for name, tag, script in REPORTS:
        path = w/(name+'-v249.json')
        r = load(path)
        script = 'tools/'+script+'-v249.py'
        require(r['parent_sha256'] == PARENT_SHA and
                r['script_sha256'] == sha(ROOT/script),
                'report identity ' + name)
        actual = r.get('cc1_sha256', r.get('driver_selection', {}).get('cc1'))
        require(actual == ccsha and not r['source_complete'] and
                not r['deployment_ready'], 'report scope ' + name)
        reports[name] = r
        report_hashes[manifest(tag, 249)] = sha(path)
        scripts[script] = sha(ROOT/script)

    r = reports['runtime']
    require(r['archive_sha256'] == p['archive_sha256'] and
            len(r['archive_sha256']) == 20 and r['archive_members'] == 263
            and r['driver_selection'] == p['driver_selection'] and
            r['changed_g3_objects'] == 0 and len(r['gcc_objects']) == 72
            and all(x['identical'] for x in r['gcc_objects']), 'runtime scope')
    f = reports['floating']
    require(f['identical'] == 126 and f['translation_units'] == 300 and
            len(f['rows']) == 126 and all(x['identical'] for x in f['rows']),
            'floating scope')
    i = reports['image-forms']
    require(i['runtime_report_sha256'] == sha(w/'runtime-v249.json') and
            i['floating_report_sha256'] == sha(w/'floating-v249.json') and
            i['natural_report_sha256'] == p['manifests'][manifest('CARRY-NATURAL', 248)],
            'image ancestry')
    require(len(i['natural']) == 924 and i['natural_roots'] == 669 and
            len(i['floating']) == 126 and
            sum(x['root_count'] for x in i['floating']) == 426 and
            len(i['forms']) == 2254 and len(i['hook_rows']) == 14,
            'image scope')
    hook = load(args.hooks)
    require(sha(args.hooks) == i['hook_results_sha256'] and len(hook) == 16 and
            sum(len(x['synthetic']) for x in hook) == 384, 'hook scope')
    old = load(M/manifest('IMAGE-FORMS', 241))
    for key in ('natural', 'floating', 'forms', 'policies', 'counts', 'hook_rows'):
        require(i[key] == old[key], 'image ledger drift ' + key)
    report_hashes[manifest('FLOATING-HOOKS', 249)] = sha(args.hooks)

    index = reports['index']
    old = load(M/manifest('INDEX-RETAINED', 241))
    require(index['rows'] == old['rows'] and len(index['rows']) == 16,
            'AC0 object identity')
    compare_rows(index['store'], old['store'], ('cell',),
                 ('object_sha256', 'printer_sha256'))
    require(len(index['store']) == 4, 'sign-store domain')

    inj = reports['injections']
    require(len(inj['injections']) == 24 and
            sum(x['witnesses'] for x in inj['injections']) == 864,
            'injection scope')
    old = load(M/manifest('INJECTION-REBIND', 241))
    compare_rows(inj['injections'], old['injections'], ('configuration',),
                 ('witnesses', 'assembly_sha256', 'image_sha256',
                  'map_sha256', 'selected'))
    obs = reports['observer']
    require(obs['report_sha256'] == sha(w/'injections-v249.json') and
            obs['image_report_sha256'] == sha(w/'image-forms-v249.json') and
            obs['exact_image_map_bindings'] == 96 and
            obs['marked_intervals'] == 1536 and
            obs['old_extra_read_rejected'] and obs['sc_negative_traces'] == 16,
            'observer scope')
    require(obs['transactions'] == load(M/manifest('OBSERVER-VERIFY', 241))[
        'transactions'], 'transaction semantics')

    sup = reports['supplementary']
    require(sup['compiled_configurations'] == sup['scalar_configurations'] == 80,
            'supplementary scope')
    compare_rows(sup['rows'], load(M/manifest('SUPPLEMENTARY-PROVENANCE', 241))[
        'rows'], ('cell',), ('input_sha256', 'assembly_sha256', 'trace_rows',
                           'split_rows', 'late_rows', 'scalar_rows'))

    # The current static inventory has two additional carry alternatives.
    # Preserve the witness source for every row, but not a new PASS flag.
    inventory = load(M/manifest('MD-INVENTORY', 248))
    require(inventory['cc1_sha256'] == ccsha and
            len(inventory['actual_cc1_states']) == 64, 'MD identity')
    definitions = {d['id']: d for d in inventory['definitions']}
    static = load(M/manifest('REBIND-AUDIT', 241))['static_paths']
    rows = {r['id']: dict(r, evidence_checkpoint=241) for r in static}
    require(len(rows) == 382, 'v241 path domain')
    for version, tag, status in EXTENSIONS:
        for x in load(M/manifest(tag, version))['paths']:
            r = rows[x['id']]
            require(r['status'] == 'unobserved-template-context-review' and
                    r['code'] == x['code'], 'extension domain ' + x['id'])
            r.update(status=status, evidence_checkpoint=version)
    carry = load(M/manifest('CARRY-OVERLAP-AUDIT', 248))
    for d in carry['changed_definitions']:
        olds = [n for n, r in rows.items() if r['code'] == d['code']]
        require(len(olds) == 1 and rows[olds[0]]['status'] ==
                'unobserved-template-context-review', 'old carry path')
        del rows[olds[0]]
        current = definitions[d['new_id']]
        require(current['alternatives'] == d['alternatives'], 'carry MD')
        for a in d['alternatives']:
            rows[a['id']] = dict(id=a['id'], code=d['code'],
                                 definition=d['new_id'],
                                 definition_sha256=current['sha256'],
                                 constraints=a['constraints'],
                                 status='targeted-carry-regression-witness',
                                 evidence_checkpoint=248)
    require(Counter(r['status'] for r in rows.values()) ==
            p['static_path_states'] and len(rows) == 384, 'static domain')
    missing = []
    for row in rows.values():
        d = definitions[row['definition']]
        require(d['sha256'] == row['definition_sha256'] and
                any(g['code'] == row['code'] for g in d['generated']),
                'static MD identity ' + row['id'])
        if row['status'] == 'unobserved-template-context-review':
            missing.append(dict(id=row['id'], code=row['code'],
                                line=d['line'], guard=d['guard'],
                                operands=d['operands'],
                                constraints=row['constraints'],
                                template=row['template']))
    require(len(missing) == 27, 'remaining domain')

    result = dict(schema='gcc-pdp6-rebind-partial-v249',
                  checkpoint='v249', compiler_version='v248',
                  parent_sha256=PARENT_SHA, cc1_sha256=ccsha,
                  compiler_build=str(build), private_prefix=str(prefix),
                  private_work=str(w), manifest_sha256=ancestry,
                  manifests=report_hashes, scripts_sha256=scripts,
                  script_sha256=sha(__file__), source_sha256=p['source_sha256'],
                  retained_source_drift=drift, generated=p['generated'],
                  driver_selection=p['driver_selection'],
                  archive_sha256=p['archive_sha256'],
                  tools_sha256=p['tools_sha256'],
                  archive_rebuild_complete=True, archive_members=263,
                  g3_objects_identical=72, floating_translation_units=300,
                  floating_configurations=126, natural_configurations=924,
                  natural_image_replay_complete=True, hook_configurations=16,
                  hook_synthetic_checks=384, hook_objects=14,
                  historical_observed_forms_rebound=2254,
                  index_cells=16, store_cells=4,
                  retained_additional_index_forms=8,
                  full_current_form_ledger_rebound=False,
                  injection_configurations=24, injection_witnesses=864,
                  synthetic_rebind_complete=True,
                  transaction_configurations=96, transaction_intervals=1536,
                  transaction_observer_rebind_complete=True,
                  supplementary_producer_cells=80,
                  main_producer_cells_pending=844,
                  producer_provenance_rebind_complete=False,
                  static_path_states=p['static_path_states'],
                  static_candidate_witnesses=352, static_paths=384,
                  static_unwitnessed_after_printer=27,
                  static_work_queue=sorted(missing, key=lambda x:(x['code'],x['id'])),
                  static_context_evidence_rebind_complete=False,
                  static_context_review_required=283,
                  dynamic_context_review_required=121, lowering_roots=104,
                  current_das_requalified=False, kcc_requalified=False,
                  new_guest_runs=0, source_complete=False, deployment_ready=False)
    with args.output.open('x', encoding='ascii') as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write('\n')
    print('PASS partial rebind: 20 archives, 72 G3, 1050 images, 864 injections, '
          '96 transactions, 80 supplementary producers; 27 exact static TODOs')


if __name__ == '__main__':
    main()
