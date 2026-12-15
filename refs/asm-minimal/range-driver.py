"""Expand the existing range fixture; use the existing p10run harness."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parent.parent / "asm-skill-evaluation" / "negative-interval-driver.s"
s = source.read_text(encoding="ascii")
a = s.index("movei 7,0d1\n")
b = s.index("movei 7,0d2\n")
tail = s.index("setzm fail_id\n")
block = s[a:b]
values = sorted(set(list(range(-32, 33)) + [
    -(1 << 35), -(1 << 35) + 1,
    -(1 << 18) - 1, -(1 << 18), -(1 << 18) + 1,
    (1 << 35) - 1, (1 << 35) - 2,
    (1 << 18) - 1, 1 << 18, (1 << 18) + 1,
]))
assert len(values) == 75
out = s[:a]
for i, x in enumerate(values, 1):
    case = block.replace("movei 7,0d1\n", "movei 7,0d%d\n" % i)
    case = case.replace("0o400000000000", "0o%012o" % (x & ((1 << 36) - 1)))
    case = case.replace("came 1,[0o000000000000]", "came 1,[0o%012o]" % int(-16 <= x < 0))
    out += case
sys.stdout.write(out + s[tail:])
