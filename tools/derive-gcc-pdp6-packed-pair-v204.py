#!/usr/bin/env python3
"""Replay an existing GNU-extension fixture with an enclosing layout.

The original SCmode test supplies every floating value, operation and
physical-word oracle. Only the root layout and parameter provenance
are varied. No new complex arithmetic implementation is introduced.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/'tests/semantic/regression/gcc-packed-complex-words-v1.c'
NAMES=('gcc-pdp6-packed-pair-embedded-v204.c',
       'gcc-pdp6-packed-pair-parameter-v204.c')


def replace(text,old,new):
    if text.count(old)!=1:
        raise ValueError('fixture transformation anchor '+old)
    return text.replace(old,new)


def source(name):
    if name not in NAMES:
        raise ValueError('unknown derived fixture')
    text=ORIGINAL.read_text(encoding='ascii')
    text=replace(text,'static struct record records[4];',
                 'struct outer { unsigned long head; struct record cells[4]; unsigned long tail; };\n'
                 'static struct outer outer;\n#define records outer.cells')
    if name==NAMES[1]:
        a=text.index('static __attribute__((noinline)) int\nmatches(')
        b=text.index('/* Independent physical-word oracle',a)
        function=text[a:b]
        # Reuse the original match body for a by-value enclosing record.
        parameter=replace(function,'matches(const volatile struct record *p, float real, float imag)',
                          'parameter(volatile struct outer p, unsigned i, float real, float imag)')
        parameter=replace(parameter,'p->value','p.cells[i].value')
        # Reuse the same component comparison on a constant index,
        # forcing a memory-home parameter in the component access path.
        fixed=replace(parameter,'parameter(volatile struct outer p, unsigned i, float real, float imag)',
                      'fixed_parameter(volatile struct outer p, float real, float imag)')
        fixed=replace(fixed,'    cf z = p.cells[i].value;\n    return __real__ z == real && __imag__ z == imag;',
                      '    return __real__ p.cells[0].value == real && __imag__ p.cells[0].value == imag;')
        text=text[:b]+parameter+fixed+text[b:]
        text=replace(text,'        CHECK(2, matches(&records[i], one, two));',
                     '        CHECK(2, matches(&records[i], one, two));\n'
                     '        CHECK(28, parameter(outer, i, one, two));\n'
                     '        CHECK(29, fixed_parameter(outer, one, two));')
    return text


if __name__=='__main__':
    import sys
    sys.stdout.write(source(sys.argv[1]))
