#!/usr/bin/env python3
"""Verify operand-dependent KA10 floating timing against executed words."""
import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
from p10perf_ka10_fixtures import (FLOAT_SOURCE, FLOAT_CHECKS,
    FLOAT_EXCEPTION_SOURCE, FLOAT_EXCEPTION_CHECKS,
    legacy_float_fixtures, ufa_negative_boundary_fixtures,
    long_float_fixtures, long_float_fraction_fixtures, long_float_signed_fixtures)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")

    def run(name, source, expected):
        path = reg.fixture(name, source)
        out = reg.run(name, "ka10", "pcjs", path, expected, stop="HALT", env=env)
        return read_profile(args.analyzer, out)

    p = run("ka10-perf-float", FLOAT_SOURCE, FLOAT_CHECKS)
    assert p["complete"] and p["intervals"] == 20, p
    # FAD: D=2; FSB: D=0, N=2; FADR: D=27, round;
    # FMP: two multiplier transitions, no normalization;
    # FDV: normalized; FSC: 26 left shifts; FADRI: D=1.
    for op, ns in [("140",4760), ("150",5140), ("144",9470),
                   ("160",8730), ("170",14100), ("132",9250), ("145",3850)]:
        assert p["opcodes"][op] == {
            "intervals": 1, "priced_intervals": 1, "nominal_ns": ns}, p

    q = run("ka10-perf-float-unpriced", FLOAT_EXCEPTION_SOURCE, FLOAT_EXCEPTION_CHECKS)
    # Float v2 includes the normal single product normalization step.
    # Rounded subtraction with left normalization and divide by zero
    # still require their own timing evidence.
    assert not q["complete"] and q["unpriced_intervals"] == 2, q
    assert q["opcodes"]["164"]["nominal_ns"] == 8730, q
    # Architectural tests only: the legacy modes are not priced.
    semantic_env = dict(env, P10PERF_KA_V1="0")
    for name, source, checks, _ in (*long_float_fixtures(reg),
                                      *long_float_fraction_fixtures(reg),
                                      *long_float_signed_fixtures(reg),
                                      *legacy_float_fixtures(reg),
                                      *ufa_negative_boundary_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "600"), env=semantic_env)
    print("p10perf-ka10-float: PASS")


if __name__ == "__main__":
    main()
