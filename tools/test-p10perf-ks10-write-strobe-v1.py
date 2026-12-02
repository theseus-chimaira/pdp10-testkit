#!/usr/bin/env python3
"""Verify write data ACK coincides with the executing memory microcycle.

Use saved native-clock DSKFA traces. Full ROM/stream verification is
performed by the paged DSKFA fixture; this is a separate edge audit.
"""
import argparse
from collections import Counter
from pathlib import Path


def audit(path):
    counts = Counter()
    pending_ack = None
    clock = 0
    ended = False
    with path.open(encoding="ascii") as stream:
        for line in stream:
            if line.startswith("KSMOS "):
                _, t, grant, ack, wait, write, address = line.split()
                assert int(t) == clock + 1 and not ended
                assert not (grant == "1" and ack == "1")
                if ack == "1" and write == "1":
                    assert pending_ack is None
                    assert wait == "1", line
                    pending_ack = int(t)
            elif line.startswith("KSRTL "):
                fields = [int(x, 16) for x in line.split()[1:]]
                assert len(fields) == 30
                assert not ended and fields[0] == clock + 1
                clock = fields[0]
                if pending_ack is not None:
                    assert clock == pending_ack
                    counts["writes"] += 1
                    if fields[22] and fields[24] and not fields[28]:
                        counts["executing"] += 1
                    elif not fields[22] and not fields[24] and fields[28]:
                        counts["early"] += 1
                    else:
                        raise AssertionError(("unexpected write phase", fields))
                    pending_ack = None
            elif line.startswith("KSRTL_END "):
                assert not ended and int(line.split()[1]) == clock
                ended = True
    assert ended and pending_ack is None and counts["writes"] > 0
    assert counts["writes"] == counts["executing"] + counts["early"]
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    args = parser.parse_args()
    before = audit(args.before)
    after = audit(args.after)
    assert before["early"] > 0, before
    assert after["early"] == 0, after
    assert before["writes"] == after["writes"], (before, after)
    print("Before:", dict(before))
    print("After: ", dict(after))
    print("KS10 write strobe PASS")


if __name__ == "__main__":
    main()
