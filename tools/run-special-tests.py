#!/usr/bin/env python3
"""Explicit dispatcher for non-matrix special tests.

This wrapper deliberately does not change SPECIAL_TESTS.tsv or the normal
compiler runner. Native DAIMOS cases are excluded pending ownership transfer.
"""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "SPECIAL_TESTS.tsv"
MANUAL_ROOTS = ROOT / "manifests/reviewed-manual-roots.tsv"
STATE_FILE = ROOT / "results/special-tests/state.json"


def entries():
    with REGISTRY.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def native(row):
    return row["id"].startswith(("native-toolchain-", "native-kcc-"))


def eligible(row):
    return row["enabled"] == "manual" and not native(row)


def aggregate_eligible(row):
    return eligible(row)


def require_reviewed_manual_roots(rows):
    """Apply the existing manual-root contract before aggregate execution."""
    fields = ("id", "group", "path")
    with MANUAL_ROOTS.open(encoding="ascii", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if tuple(reader.fieldnames or ()) != fields:
            raise SystemExit("invalid reviewed manual-root contract")
        expected = [tuple(row[key] for key in fields) for row in reader]
    actual = [tuple(row[key] for key in fields) for row in rows
              if row["enabled"] == "manual"]
    if not expected or actual != expected:
        raise SystemExit("manual-root set differs from reviewed contract; "
                         "review registrations before run-all")


def load_passes(path):
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise SystemExit("cannot read special-test state %s: %s" % (path, exc))
    if (not isinstance(state, dict) or state.get("version") != 1 or
            not isinstance(state.get("passed"), dict) or
            any(not isinstance(row, dict) for row in state["passed"].values())):
        raise SystemExit("invalid special-test state: " + str(path))
    return state["passed"]


def save_passes(path, passed):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump({"version": 1, "passed": passed}, stream, indent=2)
            stream.write("\n")
        temporary.replace(path)
    except OSError as exc:
        raise SystemExit("cannot save special-test state %s: %s" % (path, exc))
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv):
    parser = argparse.ArgumentParser(description='Run or export registered special tests.')
    parser.add_argument('command', choices=('list', 'run', 'run-all'))
    parser.add_argument('test_id', nargs='?')
    parser.add_argument('--sources-only', action='store_true',
                        help='generate assembly only; skip unsupported test roots')
    parser.add_argument('--out-dir', default=None,
                        help='source generation output directory')
    parser.add_argument('--resume', action='store_true',
                        help='resume run-all, skipping saved passes and retrying the rest')
    parser.add_argument('--state-file', type=Path,
                        help='run-all progress file (default: results/special-tests/state.json)')
    args = parser.parse_args(argv)
    if (args.resume or args.state_file is not None) and (
            args.command != 'run-all' or args.sources_only):
        parser.error('--resume and --state-file require runtime run-all')
    if args.out_dir and not args.sources_only:
        parser.error('--out-dir requires --sources-only')
    if args.command == 'list' and args.sources_only:
        parser.error('--sources-only requires run or run-all')
    rows = entries()
    selected = [row for row in rows if eligible(row)]
    if args.command == "list" and args.test_id is None:
        for row in rows:
            if row["enabled"] == "manual":
                state = "native-deferred" if native(row) else "selectable"
                print("%s\t%s\t%s" % (row["id"], state, row["path"]))
        return 0
    if args.command == "run" and args.test_id is not None:
        selected = [row for row in selected if row["id"] == args.test_id]
        if len(selected) != 1:
            raise SystemExit("unknown, ineligible or native DAIMOS test: " + args.test_id)
    elif args.command != "run-all" or args.test_id is not None:
        parser.error('expected list, run ID, or run-all')
    if args.command == "run-all":
        # Source export has its own explicit opt-in contract and launches no
        # runtime tests. The reviewed execution-root gate remains unchanged.
        if not args.sources_only:
            require_reviewed_manual_roots(rows)
        selected = [row for row in selected if aggregate_eligible(row)]
    if args.sources_only:
        from special_sources import generate_sources
        return generate_sources(selected, args.out_dir)
    state_file = (args.state_file or STATE_FILE) if args.command == 'run-all' else None
    passed = load_passes(state_file) if state_file and args.resume else {}
    # Prune stale registrations and persist the fresh start before launching any
    # child, so interruption cannot retain passes from a previous fresh run.
    passed = {row['id']: row for row in selected if passed.get(row['id']) == row}
    if state_file:
        save_passes(state_file, passed)
    failures = 0
    skipped = 0
    for row in selected:
        if row['id'] in passed:
            skipped += 1
            print('SKIP %s (saved PASS)' % row['id'], flush=True)
            continue
        result = subprocess.run([str(ROOT / "run-misc-tests.sh"), "run-id",
                                 row["id"], "--manual"], cwd=ROOT,
                                check=False)
        if result.returncode:
            failures += 1
            print("FAIL %s (exit %d)" % (row["id"], result.returncode),
                  flush=True)
        elif state_file:
            passed[row['id']] = row
            save_passes(state_file, passed)
    print("special: %d selected, %d failed" % (len(selected), failures))
    if state_file:
        print('special: %d resumed passes; progress: %s' % (skipped, state_file))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
