#!/usr/bin/env python3
"""Bind current bounded evidence to the unchanged v429 acceptance inventory.

Cell-level cost evidence is not an individual RTL-to-instruction proof.
No acceptance flag is inferred merely from observation counts.
"""
import collections
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
D = Path(sys.argv[1])
PREFIX = Path(os.environ["PDP10_PREFIX"])

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p):
    return json.loads(p.read_text())

def check(p, h):
    assert sha(p) == h, str(p)

def rows(report):
    result = {r["cell"]: r for r in report["rows"]}
    assert len(result) == len(report["rows"])
    return result

def artifact(directory, row, fields):
    for filename, key in fields.items():
        check(directory / filename, row[key])

m = ROOT / "manifests"
system = m / "PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json"
candidate = m / "PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json"
check(system, "b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042")
check(candidate, "c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7")
s, c = load(system), load(candidate)
cc = s["compiler_sha256"]
for p, h in s["files"].items():
    check(PREFIX / p, h)
for p, h in s["tool_sha256"].items():
    if p != "kcc":
        check(PREFIX / "bin" / p, h)
for p, h in c["generated_sha256"].items():
    check(D / "build-v429/gcc" / p, h)
check(D / "acceptance-v442.json", c["reports"]["acceptance"]["sha256"])
a = load(D / "acceptance-v442.json")
check(D / "inventory-v439.json", a["inventory_sha256"])
inv = load(D / "inventory-v439.json")
defs = {r["id"]: r for r in inv["definitions"]}
gen = {g["code"]: g for r in defs.values() for g in r.get("generated", [])}
assert len(defs) == 630 and len(gen) == 625
for p, h in inv["source_sha256"].items():
    check(D / "source-v429" / p, h)
names = ("producer-v448", "length-v455", "link-v450",
         "requests-v452", "forms-v453", "word-gap-v454")
reports = {n: load(D / (n + ".json")) for n in names}
hashes = {n: sha(D / (n + ".json")) for n in names}
p, l, b, q, f, w = (reports[n] for n in names)
for r in reports.values():
    assert r.get("compiler_sha256", r.get("candidate_cc1_sha256")) == cc
assert q["link_report_sha256"] == f["link_report_sha256"] == hashes["link-v450"]
assert w["forms_report_sha256"] == hashes["forms-v453"]
pr, br, fr, qr = map(rows, (p, b, f, q))
assert set(pr) == set(br) == set(fr) and len(br) == 924
assert len(qr) == 96 and set(qr) <= set(br)
ann, length = collections.Counter(), collections.Counter()
cells = collections.defaultdict(set)
lcells = collections.defaultdict(set)
for cell, r in pr.items():
    assert r["status"] == "PASS_OBSERVED" and not r["root_changed"]
    assert r["split_identical"] and r["late_identical"]
    for k in ("annotation_delta", "derived_delta", "scalar_delta"):
        assert r[k] is None or not any(r[k].values())
    artifact(D / "producer-v448" / cell, r, {
        "oracle.c": "source_sha256", "oracle.s": "assembly_sha256",
        "annotated.dobj": "object_sha256", "annotated.s": "annotation_sha256",
        "trace.log": "trace_log_sha256", "command.json": "command_sha256"})
    assert sum(n for k, n in r["annotation_counts"]) == r["annotation_records"]
    for k, n in r["annotation_counts"]:
        key = tuple(k[:2])
        ann[key] += n
        cells[key].add(cell)
    z = br[cell]
    assert z["status"] == "PASS"
    for k in ("source_sha256", "assembly_sha256", "object_sha256"):
        assert z[k] == r[k], (cell, k)
    artifact(D / "link-v450" / cell, z, {
        "oracle.dobj": "object_sha256", "guest.dxr": "image_sha256",
        "guest.map": "map_sha256"})
    t = fr[cell]
    for k in ("object_sha256", "image_sha256"):
        assert t[k] == z[k]
    artifact(D / "forms-v453" / cell, t, {
        "root.dobj": "object_sha256", "trace.log": "trace_sha256"})
    assert sum(n for k, n in t["forms"]) == t["instructions"]
assert sum(ann.values()) == 704380 and len(ann) == 182
assert l["unmodified_relink_sha256"] == cc
for filename, key in (("plain-cc1", "unmodified_relink_sha256"),
                      ("cc1", "observer_sha256"), ("final.c", "observer_source_sha256")):
    check(D / "length-v455/observer" / filename, l[key])
for r in l["rows"]:
    assert r["status"] == "PASS_OBSERVED" and r["under"] == r["over"] == 0
    base = D / "length-v455" / r["kind"] / r["cell"]
    artifact(base, r, {"oracle.c": "source_sha256", "oracle.s": "assembly_sha256",
                       "root.dobj": "object_sha256", "trace.log": "trace_sha256",
                       "boundaries.json": "boundaries_sha256"})
    actual = collections.Counter()
    for x in load(base / "boundaries.json"):
        assert x["final_length"] == x["emitted"]
        actual[tuple(x[k] for k in ("code", "alternative", "length",
                                    "final_length", "emitted", "variable"))] += 1
    assert actual == {tuple(k): n for k, n in r["lengths"]}
    assert sum(actual.values()) == r["calls"]
    for k, n in actual.items():
        length[k[:2]] += n
        lcells[k[:2]].add(r["kind"] + "/" + r["cell"])
assert len(l["rows"]) == 56 and sum(length.values()) == 119955 and len(length) == 170
for code, alt in ann.keys() | length.keys():
    assert gen[code]["role"] == "insn" and 0 <= alt < max(gen[code]["alternatives"], 1)
for cell, r in qr.items():
    assert r["status"] == "PASS"
    for k in ("object_sha256", "image_sha256", "map_sha256"):
        assert r[k] == br[cell][k]
    base = D / "requests-v452" / cell
    artifact(base, r, {"batch.txt": "batch_sha256", "watch.log": "trace_sha256"})
    assert set(r["negative_sha256"]) == {"extra-read", "missing-request"}
    for k, h in r["negative_sha256"].items():
        check(base / (k + ".log"), h)
assert sum(r["intervals"] for r in qr.values()) == q["intervals"] == 1536
assert sum(r["requests"] for r in qr.values()) == q["requests"] == 4464
assert q["negative_controls"] == 192
def word_keys(rs):
    return {(tuple(r["form"]), r["word"], r["instances"]) for r in rs}
assert word_keys(f["missing"]) == word_keys(w["joins"])
assert len(w["joins"]) == 12 and w["instances"] == 60
assert sum(r["samples"] for r in w["joins"]) == w["samples"] == 1161
assert w["repeat_identical"] and w["negative_controls"] == 5
base = D / "word-gap-v454"
check(base / "samples.tsv", w["samples_sha256"])
check(base / "repeat.tsv", w["samples_sha256"])
check(base / "vectors.tsv", w["vectors_sha256"])
for r in w["guests"]:
    artifact(base / r["cell"], r, {
        "oracle.s": "source_sha256", "guest.dxr": "image_sha256",
        "guest.map": "map_sha256", "aap.log": "aap_log_sha256",
        "simh.log": "simh_log_sha256"})
    for i, h in enumerate(r["objects"]):
        check(base / r["cell"] / ("%d.dobj" % i), h)
assert w["model_runs"] == 2 * len(w["guests"]) == 32
assert sum(r["checks"] for r in w["guests"] if not r["negative"]) * 2 == 2322
assert sum(r["instances"] for k in ("form_joins", "exact_matches", "missing")
           for r in f[k]) == f["instructions"] == 803698
assert sum(r["instructions"] for r in fr.values()) == f["instructions"]
assert len(f["forms"]) == 1673
assert {tuple(k) for k, n in f["forms"]} == {
    tuple(r["form"]) for k in ("form_joins", "exact_matches", "missing") for r in f[k]}
assert b["retained_model_runs"] == 1848
assert sum(sum(r["image_words"]) for r in br.values()) == b["resident_words"]
assert sum(r["steps"] for r in br.values()) == b["aap_steps"]

def observation(code, alt):
    k = (code, alt)
    return dict(code=code, alternative=alt, annotations=ann[k],
                length_samples=length[k], natural_cells=len(cells[k]),
                ordered_request_cells=len(cells[k] & set(qr)),
                length_cells=len(lcells[k]))

original_ids = {r["id"] for r in a["rows"]}
assert len(original_ids) == 508
summary = {}
for r in a["rows"]:
    assert r["definition_sha256"] == defs[r["current_id"]]["sha256"]
    assert not r["qualification_complete"]
    keys = set()
    if r["group"] == "semantic":
        for x in r["historical_observed_alternatives"]:
            code, alt = x["code"], x["alternative"]
            if code == 187:
                if alt == 0:
                    continue
                alt -= 1
            keys.add((code, alt))
    elif r["group"] == "dynamic":
        keys = {k for k in ann.keys() | length.keys() if k[0] in r["current_codes"]}
    # A lowering generator is not a final printer.
    obs = [observation(*k) for k in sorted(keys)]
    r["current_observed_alternatives"] = obs
    r["current_final_annotation_observations"] = sum(x["annotations"] for x in obs)
    r["current_final_length_observations"] = sum(x["length_samples"] for x in obs)
    r["current_cost_domain"] = "natural-cell-only" if any(x["natural_cells"] for x in obs) else "not-joined"
    group = summary.setdefault(r["group"], collections.Counter())
    group["obligations"] += 1
    group["annotation"] += bool(r["current_final_annotation_observations"])
    group["length"] += bool(r["current_final_length_observations"])
    group["both"] += any(x["annotations"] and x["length_samples"] for x in obs)
    group["qualification_open"] += 1
for r in a["static_paths"]:
    assert r["definition_sha256"] == defs[r["definition"]]["sha256"]
    alt = r["current_alternative"]
    r["current_observation"] = observation(r["code"], 0 if alt is None else alt) if r["current_id"] is not None and gen[r["code"]]["role"] == "insn" else None
assert len(a["static_paths"]) == 450
assert sum(r["current_id"] is None for r in a["static_paths"]) == 1
assert {(r["original_alternative"], r["current_alternative"]) for r in a["static_paths"]
        if r["code"] == 187} == {(0, None), (1, 0), (2, 1)}
a.update(schema="gcc-pdp6-current-evidence-v456", current_reports=hashes,
         current_summary=summary, natural_root_cost_instances=803698,
         natural_root_cost_forms=1673, natural_root_unjoined_words=0,
         excluded_kcc_sha256=sha(PREFIX / "bin/kcc"),
         current_scope="bounded final observations and cell-level cost/request joins; not per-context acceptance",
         qualification_complete=False, release_ready=False)
out = D / "acceptance-v456.json"
assert not out.exists()
out.write_text(json.dumps(a, indent=2, sort_keys=True) + "\n")
print(json.dumps(summary, sort_keys=True))
print("static observed", sum(bool(r["current_observation"] and r["current_observation"]["annotations"])
                             for r in a["static_paths"]),
      sum(bool(r["current_observation"] and r["current_observation"]["length_samples"])
          for r in a["static_paths"]))
print("PASS", sha(out))
