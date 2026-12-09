#!/usr/bin/env python3
"""Verify live registers, address dependencies and adjacency in foldplus."""
from pathlib import Path
import runpy


def main():
    producer = runpy.run_path(str(Path(__file__).with_name(
        'test-kcc-inactive-reg-v66x.py')))
    producer['run_fixture']('kcc-foldplus-retarget-v177.c',
                            '112 ADD retargeting controls')


if __name__ == '__main__':
    main()
