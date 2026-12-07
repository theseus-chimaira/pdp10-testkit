#!/usr/bin/env python3
"""Re-run the v116 hook checks with the independently sampled v225 costs.

Keep all historical controls and trace names. Only the four corrected
unsigned conversion sample values differ from the original expectation.
"""
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
HEADER=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp6-inline-float-prices-v225.h'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-floating-price-hooks-v116.py'))
old_cases=V['cases']
prices={k.lower():int(v) for k,v in re.findall(r'^#define PDP6_(QI_SF|HI_SF|QI_DF|HI_DF)_INLINE_SAMPLE_V225 (\d+)$',HEADER.read_text(),re.M)}
assert set(prices)=={'qi_sf','hi_sf','qi_df','hi_df'}


def cases(arch):
    return [(n,e,o,prices[n]+V['MOVE'] if n in prices else t) for n,e,o,t in old_cases(arch)]


if __name__=='__main__':
    V['main'].__globals__['cases']=cases
    V['main']()
