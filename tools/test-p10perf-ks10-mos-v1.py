#!/usr/bin/env python3
"""Verify the bounded MOS timing model independently of the CPU."""
import argparse
import importlib.machinery
import importlib.util
from pathlib import Path
import random


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, default=Path.home() /
                        "git/daimos-tools/p10perf-ks10-mos-v1.py")
    args = parser.parse_args()
    loader = importlib.machinery.SourceFileLoader("ksmos", str(args.tool))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    model = importlib.util.module_from_spec(spec)
    loader.exec_module(model)
    m = model.MOS()
    r = m.read(0)
    assert (r.command, r.response, r.available) == (0, 6, 6)
    assert r.wait(0) == 6 and r.wait(4) == 2 and r.wait(9) == 0
    assert m.local_read(2) == 0 and m.available == 6
    r = m.read(3, corrected=True)
    assert (r.command, r.response, r.available) == (6, 13, 13)
    # A late write reserves the controller before write data exists.
    w = m.write(7, 18, recovery=4)
    assert (w.command, w.data, w.available) == (13, 18, 22)
    assert w.wait(9) == 4 and w.wait(18) == 0
    r = m.read(19)
    assert (r.command, r.response) == (22, 28)
    # Independent exhaustive scheduling bounds on fresh controllers.
    count = 0
    for busy in range(13):
        for req in range(13):
            for data in range(13):
                for recovery in range(1, 7):
                    m = model.MOS()
                    m.available = busy
                    w = m.write(req, data, recovery=recovery)
                    # Walk time one tick at a time instead of using max().
                    t = req
                    while t < busy:
                        t += 1
                    assert w.command == t
                    d = t+1
                    while d < data:
                        d += 1
                    assert w.data == d
                    release = d
                    while release-t < 6 or release-d < recovery:
                        release += 1
                    assert w.available == release and m.available == release
                    assert w.wait(req) == t-req
                    count += 1
    # In a mixed stream no command can overlap the prior MOS occupancy.
    rng = random.Random(901)
    m = model.MOS()
    req = 0
    last = 0
    for _ in range(4096):
        req += rng.randrange(0, 15)
        if rng.randrange(2):
            event = m.read(req, corrected=bool(rng.randrange(2)))
        else:
            event = m.write(req, req+rng.randrange(0, 15), recovery=3)
        assert event.command >= last and event.command >= req
        assert event.available-event.command >= 6
        last = event.available
        assert m.available == last
        count += 1
    for fn in (lambda: m.read(-1), lambda: m.read(0),
               lambda: m.read(req, corrected=1),
               lambda: m.write(req, req, recovery=0)):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("invalid input accepted")
    print("MOS PASS %d schedules" % count)


if __name__ == "__main__":
    main()
