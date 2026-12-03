#!/usr/bin/env python3
"""Collect review candidates for compiler instruction pricing.

This lexical inventory is intentionally conservative: it includes
other CPU branches and disabled templates. It is not a reachability
proof. Dynamic mnemonic generation, assembler rewrites, preprocessor
branches and linked runtime objects require separate review.
"""

import argparse
from bisect import bisect_left
import hashlib
import json
from pathlib import Path
import re


def mnemonic_table(path):
    text = path.read_text()
    compact = text.split('das_op_compact[DAS_OP_COMPACT_COUNT] = {', 1)[1].split('};', 1)[0]
    six = text.split('das_op_six[DAS_OP_SIX_COUNT] = {', 1)[1].split('};', 1)[0]
    info = text.split('das_op_info_six[] = {', 1)[1].split('};', 1)[0]
    pairs = r'DAS_W\((0[0-7]+)\),?\s*/\* ([A-Z][A-Z0-9]*) \*/'
    rows = {name: int(value, 8) & 0o1777 for value, name in re.findall(pairs, compact)}
    packed = [int(x, 8) for x in re.findall(r'DAS_W\((0[0-7]+)\)', info)]
    for i, (_, name) in enumerate(re.findall(pairs, six)):
        rows[name] = (packed[i//3] >> ((2-i%3)*10)) & 0o1777
    if len(rows) != 390 or rows['MOVE'] != 0o200 or rows['DMOVEM'] != 0o1124:
        raise ValueError('unexpected DAS mnemonic table; review extractor')
    return rows


def code_lines(text):
    """Remove C comments without deleting newlines or quoted text."""
    token = r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*[\s\S]*?\*/|//[^\n]*'
    return re.sub(token, lambda m: ('\n'*m[0].count('\n') + ' ')
                  if m[0].startswith(('/*', '//')) else m[0], text)


def collect(root, table, run_dir):
    gcc = root/'pdp10-gcc/gcc/config/pdp10'
    kcc = root/'kcc'
    sources = [gcc/'pdp10.md', gcc/'pdp10.c', gcc/'pdp10.h', gcc/'libgcc1.s']
    sources += sorted(gcc.glob('*.asm')) + sorted(gcc.rglob('*.s'))
    sources += sorted(kcc.glob('cc*.c')) + sorted(kcc.glob('cc*.h'))
    sources += sorted((kcc/'runtime').rglob('*.s'))
    sources = sorted(set(sources))
    candidates, emitted, hashes, dynamic = {}, {}, {}, []

    def hit(bucket, mnemonic, path, lineno, kind):
        if mnemonic not in table:
            return
        row = bucket.setdefault(mnemonic, {'opcode_octal': '%03o' % (table[mnemonic]&0o777),
            'sources': {}, 'das_nonbase_flag': bool(table[mnemonic]&0o1000)})
        # A first location and occurrence count per file/kind suffice
        # for locating templates without retaining every generated line.
        evidence = row['sources'].setdefault(path, {}).setdefault(kind,
            {'first_line': lineno, 'count': 0})
        evidence['count'] += 1

    # Match the first mnemonic on an assembly line, including labels.
    asm = re.compile(r'^\s*(?:[^\s:]+:\s*)*([A-Za-z][A-Za-z0-9]*)\b(?!:)')
    # Strip labels before matching, so a label-only line cannot
    # backtrack into the opcode capture (e.g. dmul:).
    def mnemonic(line):
        line = re.sub(r'^\s*(?:[^\s:]+:\s*)+', '', line)
        return asm.match(line)
    quoted = re.compile(r'"(?:\\.|[^"\\])*"')
    for p in sources:
        rel = str(p.relative_to(root))
        raw = p.read_bytes()
        hashes[rel] = hashlib.sha256(raw).hexdigest()
        text = raw.decode('utf-8', errors='replace')
        if p.suffix == '.md':
            text = re.sub(r'^[ \t]*;[^\n]*', '', text, flags=re.M)
        text = code_lines(text)
        if p.suffix.lower() in ('.s', '.asm'):
            fragments = enumerate(text.splitlines(), 1)
        else:
            # GCC machine descriptions include multiline @ alternatives.
            # Walk complete quoted strings, not just individual lines.
            line_breaks = [m.start() for m in re.finditer('\n', text)]
            fragments = ((bisect_left(line_breaks, m.start())+1, m[0][1:-1])
                         for m in quoted.finditer(text))
        for n, fragment in fragments:
            for offset, line in enumerate(fragment.split('\n')):
                for part in re.split(r'\\[n;]', line.replace(r'\t', ' ')):
                    match = mnemonic(part)
                    if match:
                        hit(candidates, match[1].upper(), rel, n+offset, 'literal-candidate')
        if p.name == 'cccode.h':
            for n, line in enumerate(text.splitlines(), 1):
                m = re.search(r'\bopcode\(P_\w+,\s*"([A-Z]+)"', line)
                if m:
                    # KCC outop() appends condition and result suffixes.
                    # Keep valid assembler spellings as review candidates,
                    # not a claim that every suffix is reachable.
                    base = m[1]
                    for suffix in ('', 'I', 'M', 'B', 'S', 'A', 'E', 'N', 'L', 'G', 'LE', 'GE'):
                        hit(candidates, base+suffix, rel, n, 'kcc-pcode-family-candidate')
    for name in ('pdp10-gcc/gcc/config/pdp10/pdp10.c',
                 'pdp10-gcc/gcc/config/pdp10/pdp10.md', 'kcc/ccout.c',
                 'kcc/ccasmb.c', 'das/das.c'):
        dynamic.append(name)
    hashes['das/das.c'] = hashlib.sha256((root/'das/das.c').read_bytes()).hexdigest()
    files = sorted(run_dir.glob('cells/*/asm/*.s'))
    if not files:
        raise ValueError('no generated assembly in run directory')
    for p in files:
        rel = str(p.relative_to(run_dir))
        for n, line in enumerate(p.read_text(errors='replace').splitlines(), 1):
            m = mnemonic(line)
            if m:
                hit(emitted, m[1].upper(), rel, n, 'generated-assembly')
    return {'schema': 'p10perf-source-candidates-v2', 'source_complete': False,
            'scope': 'lexical candidates across targets; generated assembly from selected run only',
            'source_sha256': hashes, 'source_candidates': candidates,
            'generated_assembly_files': len(files), 'generated_mnemonics': emitted,
            'generated_missing_from_candidates': sorted(set(emitted)-set(candidates)),
            'dynamic_review_required': dynamic,
            'unresolved': ['target reachability', 'dynamic mnemonic generation',
                'assembler rewrites', 'linked runtime objects', 'operand forms']}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--git-root', type=Path, default=Path.home()/'git')
    ap.add_argument('--run-dir', required=True, type=Path)
    ap.add_argument('--output', required=True, type=Path)
    args = ap.parse_args()
    table = mnemonic_table(args.git_root/'das/das.c')
    result = collect(args.git_root, table, args.run_dir)
    with args.output.open('x', encoding='ascii') as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write('\n')
    print('Source files: %d; candidate mnemonics: %d; generated mnemonics: %d' %
          (len(result['source_sha256']),len(result['source_candidates']),len(result['generated_mnemonics'])))
    print('Generated names missing from lexical candidates:',
          ', '.join(result['generated_missing_from_candidates']) or 'none')
    print('Source-complete coverage: NOT ESTABLISHED')


if __name__ == '__main__':
    main()
