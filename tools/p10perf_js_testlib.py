"""Shared setup and report reading for JavaScript CPU timing tests."""
import importlib.util
import json
from pathlib import Path
import subprocess


def backend_env(backend, **settings):
    """Use the existing batch fixture runner and its isolated compiler prefix."""
    spec = importlib.util.spec_from_file_location(
        "reg", Path(__file__).with_name("test-p10run-backends.py"))
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    return reg, dict(reg.ENV, P10RUN_JS_RUNNER=backend, **settings)


def read_profile(analyzer, directory):
    """Read the analyzer's validated guest profile without changing its schema."""
    return json.loads(subprocess.check_output(
        [str(analyzer), "report", "--json", str(directory / "guest.report.txt")],
        text=True))
