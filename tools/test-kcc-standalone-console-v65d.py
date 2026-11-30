#!/usr/bin/env python3
"""Exercise the shared console fixture using KCC's private va_list ABI."""
from pathlib import Path
from runpy import run_path

if __name__ == "__main__":
    script = Path(__file__).with_name("test-gcc-standalone-console-v61e.py")
    run_path(str(script))["main"]("kcc")
