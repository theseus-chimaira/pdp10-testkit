#!/usr/bin/env python3
"""Apply the existing V60A/V202 physical-word access policy to V899.

Reuse the exact retained V202 AAP observer and the V839 guest runner's
linked images. The fixture owns two bytes in each field; a store is one
preserving operation per affected word, either a combined native DPB
request or the old separate read and write. Reads must not fetch extra
words. No new observer or simulator instrumentation is required.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--boundary', type=Path, required=True)
    parser.add_argument('--observer', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert sha(args.observer) == (
        '5f2bfcedab8b77fdf9f66fcf83a202ec86d26fe01f7470a558a884fb96810fa4')
    report = []
    for d in sorted(args.boundary.iterdir()):
        if not d.is_dir():
            continue
        q = d / 'aap'
        mp = q / 'native18-alias-v671.map'
        batch = q / 'native18-alias-v671-batch-v1.txt'
        image = q / 'native18-alias-v671.dxr'
        addr = {n: int(x, 8) for n, x in
                (line.split() for line in mp.read_text().splitlines())}
        base, marker = addr['watch_scalar'], addr['phase']
        log = d / 'watch-v1025.log'
        env = dict(os.environ, WATCH202_S=format(base, 'o'),
                   WATCH202_P='0777700', WATCH202_M=format(marker, 'o'))
        with log.open('wb') as out:
            subprocess.run([args.observer, batch], env=env, stdout=out,
                           stderr=subprocess.STDOUT, check=True, timeout=60)
        groups, current = [], None
        text = log.read_text()
        for line in text.splitlines():
            if not line.startswith('WATCH202 '):
                continue
            _, a, r, w = line.split()
            a, r, w = int(a, 8), int(r), int(w)
            if a == marker:
                assert w == 1, (d, line)
                if current is None:
                    current = []
                else:
                    groups.append(current)
                    current = None
            elif current is not None:
                current.append((a, r, w))
        assert current is None and len(groups) == 112, d
        expected = []
        opt = d.name.rsplit('-', 1)[1]
        for _ in range(7):
            for i in range(4):
                for pos in (7 * i, 7 * i + 2):
                    words = range(base + pos // 4, base + (pos + 1) // 4 + 1)
                    if opt != 'O0':
                        expected.append([(a, 1, 1) for a in words])
                    else:
                        expected.append([t for a in words for t in
                                         ((a, 1, 0), (a, 0, 1))])
                    expected.append([(a, 1, 0) for a in words])
        assert groups == expected, (d, [(i, a, b) for i, (a, b) in
                                        enumerate(zip(groups, expected)) if a != b])
        assert 'P10RUN_STOP_V1 HALT' in text
        assert all('P10RUN_WORD_V1 %d %06o 000000000000' % (i, addr[n]) in text
                   for i, n in enumerate(('__test_exit', 'fail_id')))
        report.append(dict(profile=d.name, intervals=len(groups),
                           requests=sum(map(len, groups)),
                           observer_sha256=sha(args.observer),
                           image_sha256=sha(image), map_sha256=sha(mp),
                           log_sha256=sha(log), groups=groups))
        print(d.name, 'PASS', len(groups), sum(map(len, groups)), flush=True)
    assert len(report) == 16
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print('RESULT', len(report), 'profiles',
          sum(x['intervals'] for x in report), 'intervals',
          sum(x['requests'] for x in report), 'requests')


if __name__ == '__main__':
    main()
