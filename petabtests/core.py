"""Lookup of test cases."""

import os
import re
from collections.abc import Iterable
from pathlib import Path

from .C import CASES_DIR

__all__ = ["get_cases", "get_cases_dir"]

test_formats = ("sbml", "pysb")
test_versions = ("v1.0.0", "v2.0.0")


def get_cases_dir(format_: str, version: str) -> Path:
    """Get the directory of the test cases for the given PEtab version and
    model format."""
    return CASES_DIR / version / format_


def get_cases(format_: str, version: str) -> Iterable[str]:
    """Get the list of test case IDs for the given PEtab version and model
    format."""
    cases_dir = get_cases_dir(format_=format_, version=version)
    if not cases_dir.exists():
        return []
    return sorted(
        f.name
        for f in os.scandir(cases_dir)
        if f.is_dir() and re.match(r"^\d+$", f.name)
    )
