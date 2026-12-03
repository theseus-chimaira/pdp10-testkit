#!/usr/bin/env python3
"""Exhaustive KI10 shift count decoding against an independent word oracle."""

import argparse
import os
from pathlib import Path
import subprocess


# Exercise actual XCT, not a second emulator or a timing-only function.
# BigInt is used only in the independent host-side test oracle.
PROBE = r"""
const assert = require('node:assert/strict');
const path = require('node:path');
const root = process.argv[1];
const m = require(path.join(root, 'node.js')).createMachine({console:{log(){}}});
const {CPU, XCT, resetCPU} = m.context;
const word = 1n << 36n, mag = 1n << 35n;
const mask = word - 1n;
const ops = [0o240, 0o241, 0o242, 0o244, 0o245, 0o246];

function oracle(op, a, b, count) {
    if (!count) return [a, b];
    const n = BigInt(count);
    if (op === 0o240 || op === 0o244) {
        const combined = op === 0o244;
        const width = combined ? 70n : 35n;
        const base = 1n << width;
        const sign = a >= mag ? mag : 0n;
        let value = combined ? (a % mag)*mag+b%mag : a%mag;
        if (sign) value -= base;
        value = (n > 0n ? value << n : value >> -n) & (base-1n);
        return combined ? [sign+value/mag, sign+value%mag] : [sign+value,b];
    }
    const combined = op >= 0o244;
    const width = combined ? 72n : 36n;
    const fullMask = (1n << width)-1n;
    let value = combined ? a*word+b : a;
    if (op === 0o241 || op === 0o245) {
        const rot = (n%width+width)%width;
        value = ((value<<rot)|(value>>(width-rot))) & fullMask;
    } else {
        value = (n > 0n ? value<<n : value>>-n) & fullMask;
    }
    return combined ? [value>>36n, value&mask] : [value,b];
}

let cases = 0;
function check(op, ac, ea, a, b, count, ix = 0) {
    resetCPU();
    CPU.accumulator[ac] = Number(a);
    CPU.accumulator[(ac+1)%16] = Number(b);
    if (ix) CPU.accumulator[ix] = 1;
    const y = ix ? (ea+0o777777)%0o1000000 : ea;
    const instruction = op*2**27+ac*2**23+ix*2**18+y;
    XCT(instruction, 0);
    const actual = [BigInt(CPU.accumulator[ac]), BigInt(CPU.accumulator[(ac+1)%16])];
    const expected = oracle(op,a,b,count);
    assert.deepEqual(actual, expected,
        `op=${op.toString(8)} AC=${ac.toString(8)} EA=${ea.toString(8)} count=${count}`);
    if (!count) assert.equal(CPU.flags, 0, 'zero count must not change flags');
    ++cases;
}

try {
    // DBKAJ words 34645, 34755, 34765 and their data/expected words.
    // These are independent historical tests of +0 and -256 decoding.
    const a=0o230703603700n, b=0o770037600377n;
    assert.deepEqual(oracle(0o241,a,b,-256),[0o011434170174n,b]);
    assert.deepEqual(oracle(0o245,a,b,-256),[0o037401770017n,0o751434170174n]);
    check(0o241,2,0o400,a,b,0);
    check(0o241,2,0o400000,a,b,-256);
    check(0o245,2,0o400000,a,b,-256);
    const operands = [[a,b],[0o623456701234n,0o254321076543n],
                      [0n,1n],[mask,mask],[mag,0n]];
    for (const op of ops) for (const sign of [0,1])
        for (let low=0; low<256; ++low)
            for (const middle of [0,0o125400,0o377400])
                for (const [hi,lo] of operands) {
                    const ea = sign*0o400000+middle+low;
                    const count = low-sign*256;
                    check(op,1,ea,hi,lo,count);
                    check(op,15,ea,hi,lo,count,4);
                }
    console.log(`KI10 shift count oracle PASS (${cases} actual XCT cases)`);
} finally {m.close();}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-root", default=os.environ.get(
        "P10RUN_PDP10_JS", str(Path(os.environ["PDP10_PREFIX"]) / "share/pdp10-js")))
    args = parser.parse_args()
    subprocess.run(["node", "-e", PROBE, str(Path(args.cpu_root).resolve())],
                   check=True)


if __name__ == "__main__":
    main()
