#!/usr/bin/env python3
import sys
MASK = (1 << 36) - 1
HALF = (1 << 18) - 1
data = open(sys.argv[1], "rb").read()
words = [int.from_bytes(data[i:i + 8], "little") & MASK
         for i in range(0, len(data), 8)]
image_words = (words[1] >> 18) & HALF
# The indexed current-location reference has no provable fixed span.
# Since the v46 layout repair, it must protect the entire source unit.
# The separate zero-store-fault fixture still requires a positive SETZB
# fold when no unknown relative address is present.
if image_words != 11:
    raise SystemExit("guarded image is %d words, expected 11" % image_words)
image = words[2:2 + image_words]
ops = [((w >> 27) & 0o777, (w >> 23) & 0o17) for w in image]
expected = [(op, ac) for ac in (1, 5, 2, 3, 4)
            for op in (0o201, 0o202)] + [(0o254, 4)]
if ops != expected:
    raise SystemExit("unknown indexed current-location span was folded")
if (image[9] & HALF) != 9 or ((image[9] >> 18) & 0o17) != 4:
    raise SystemExit("current-location indexed EA changed")
print("DAS zero-store whole-unit layout guard passed")
