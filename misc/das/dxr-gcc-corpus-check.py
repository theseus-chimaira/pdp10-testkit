#!/usr/bin/env python3
import sys
MASK = (1 << 36) - 1
HALF = (1 << 18) - 1

EXPECT = {
    'basic': [
        {'entry': 13, 'image': 27, 'bss': 0, 'relocs': [16, 20]},
        {'entry': 13, 'image': 26, 'bss': 0, 'relocs': [0, 11, 15, 19]},
    ],
    'data': [
        {'entry': 10, 'image': 21, 'bss': 0, 'relocs': [4, 5, 13, 14]},
        {'entry': 9, 'image': 21, 'bss': 0, 'relocs': [3, 4, 12, 13]},
        {'entry': 7, 'image': 17, 'bss': 0, 'relocs': [2, 3, 9, 10]},
    ],
    'branch': [
        {'entry': 18, 'image': 30, 'bss': 0, 'relocs': [8, 12, 21, 23]},
        {'entry': 18, 'image': 29, 'bss': 0, 'relocs': [0, 8, 12, 16, 20, 22]},
    ],
}

def six(s):
    w = 0
    for ch in s:
        w = (w << 6) | (ord(ch) - 32)
    return w & HALF

def read_words(path):
    data = open(path, 'rb').read()
    if len(data) % 8:
        raise SystemExit('DXR host container length is not a word multiple')
    return [int.from_bytes(data[i:i+8], 'little') & MASK
            for i in range(0, len(data), 8)]

def reloc_bits(words, image_words):
    out = []
    rel = words[2 + image_words:]
    for i, rw in enumerate(rel):
        for j in range(36):
            if rw & (1 << (35 - j)):
                out.append(i * 36 + j)
    return out

if len(sys.argv) != 3:
    raise SystemExit('usage: dxr-gcc-corpus-check.py name file.dxr')
name = sys.argv[1]
if name not in EXPECT:
    raise SystemExit('unknown corpus case: ' + name)
words = read_words(sys.argv[2])
if len(words) < 3:
    raise SystemExit(name + ': DXR too short')
magic = words[0] >> 18
entry = words[0] & HALF
image_words = words[1] >> 18
bss_words = words[1] & HALF
reloc_words = (image_words + 35) // 36
if magic != six('DXR'):
    raise SystemExit(name + ': bad DXR magic')
if len(words) != 2 + image_words + reloc_words:
    raise SystemExit(name + ': wrong DXR word count')
bits = reloc_bits(words, image_words)
got = {
    'entry': entry,
    'image': image_words,
    'bss': bss_words,
    'relocs': bits,
}
# Exact relocated instructions and literal/data words in the current
# native71 O0 compiler output. Do not accept a wrong relocation merely
# because its bitmap and image length match.
CURRENT = {
    ('basic', 13, 26): {0: 0o270740000031, 11: 0o274740000031,
                        15: 0o260740000030, 19: 0o260740000000,
                        25: 0o000004000004},
    ('data', 7, 17): {2: 0o350000000020, 3: 0o200200000020,
                       9: 0o260740000017, 10: 0o260740000000,
                       16: 0o000000000123},
    ('branch', 18, 29): {0: 0o270740000034, 8: 0o254000000015,
                          12: 0o254000000006, 16: 0o274740000034,
                          20: 0o260740000033, 22: 0o260740000000,
                          28: 0o000004000004},
}
for offset, expected in CURRENT.get((name, entry, image_words), {}).items():
    if words[2 + offset] != expected:
        raise SystemExit('%s: wrong image word at offset %d' % (name, offset))

if got not in EXPECT[name]:
    raise SystemExit('%s: unrecognized compiler-output profile %r' %
                     (name, got))
