#!/usr/bin/env python3
"""Bounded dispatch checks; never execute real compiler or guest tests."""
import importlib.util
from pathlib import Path
from unittest.mock import patch
import csv
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "special_runner", ROOT / "tools/run-special-tests.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

rows = runner.entries()
manual = [row for row in rows if row["enabled"] == "manual"]
selectable = [row for row in manual if runner.eligible(row)]
historical = [row for row in manual if row["profile"] == "historical"]
aggregate = [row for row in manual if runner.aggregate_eligible(row)]
assert not historical and aggregate == selectable
native = [row for row in manual if runner.native(row)]
with (ROOT / "manifests/reviewed-manual-roots.tsv").open(
        encoding="ascii", newline="") as stream:
    pinned = list(csv.DictReader(stream, delimiter="\t"))
assert pinned and tuple(pinned[0]) == ("id", "group", "path")

# Exercise the existing contract independently of current registry drift.
# No real test command is launched by these controls.
reviewed = [dict(row, enabled="manual", profile="host") for row in pinned]
with tempfile.TemporaryDirectory(prefix="special-dispatch-") as state_dir, \
        patch.object(runner, "STATE_FILE", Path(state_dir) / "state.json"), \
        patch.object(runner, "entries", return_value=reviewed), \
        patch.object(runner.subprocess, "run") as launch:
    launch.return_value.returncode = 0
    assert runner.main(["run-all"]) == 0
    assert [call.args[0][2] for call in launch.call_args_list] == [
        row["id"] for row in reviewed]

mutations = (
    reviewed[:-1],
    list(reversed(reviewed)),
    [dict(reviewed[0], path="unreviewed.py")] + reviewed[1:],
    reviewed + [dict(reviewed[0], id="unreviewed-test-root")],
)
for changed in mutations:
    with patch.object(runner, "entries", return_value=changed), \
            patch.object(runner.subprocess, "run") as launch:
        try:
            runner.main(["run-all"])
        except SystemExit as exc:
            assert "differs from reviewed contract" in str(exc), exc
        else:
            raise AssertionError("aggregate admitted an unreviewed manual root")
        launch.assert_not_called()
print("Reviewed manual-root dispatch: positive and four negative controls PASS")

assert [(r["id"], r["group"], r["path"]) for r in manual] == [
    (r["id"], r["group"], r["path"]) for r in pinned], \
    "manual-root set differs from reviewed contract"
assert pinned
assert len(native) == 0, len(native)
assert len(selectable) == len(pinned), len(selectable)
assert not set(x["id"] for x in native) & set(x["id"] for x in selectable)

calls = []

class Result:
    def __init__(self, code):
        self.returncode = code


def fake_run(args, cwd, check):
    assert cwd == ROOT and check is False
    assert args[:2] == [str(ROOT / "run-misc-tests.sh"), "run-id"]
    assert args[3] == "--manual"
    calls.append(args[2])
    return Result(1 if args[2] == selectable[0]["id"] else 0)

with tempfile.TemporaryDirectory(prefix="special-dispatch-") as state_dir, \
        patch.object(runner, "STATE_FILE", Path(state_dir) / "state.json"), \
        patch.object(runner.subprocess, "run", side_effect=fake_run):
    assert runner.main(["run", selectable[1]["id"]]) == 0
    assert calls == [selectable[1]["id"]]
    calls.clear()
    assert runner.main(["run-all"]) == 1
    assert calls == [row["id"] for row in aggregate]
    calls.clear()
    for invalid in ("native-toolchain-moved-to-daimos", "nonexistent"):
        try:
            runner.main(["run", invalid])
        except SystemExit:
            pass
        else:
            raise AssertionError("invalid test was accepted: " + invalid)
    assert not calls
    assert runner.main(["list"]) == 0
    assert not calls
print("special runner dispatch: PASS (%d selectable, 0 native roots)" %
      len(pinned))
