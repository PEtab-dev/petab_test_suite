"""List the test cases contained in the installed `petabtests` package.

Run as ``python -m petabtests``.
"""

import argparse
import itertools
import sys

from .C import CASES_DIR
from .core import get_cases, test_formats, test_versions
from .version import __version__


def main(argv: list[str] | None = None) -> int:
    """List the available test cases per PEtab version and model format.

    Returns 0 if any test cases were found, 1 otherwise.
    """
    parser = argparse.ArgumentParser(
        prog="python -m petabtests",
        description="List the PEtab test cases contained in this package.",
    )
    parser.add_argument(
        "--ids", action="store_true", help="Also list the case IDs."
    )
    args = parser.parse_args(argv)

    print(f"petabtests {__version__}: {CASES_DIR}")
    total = 0
    for version, format_ in itertools.product(test_versions, test_formats):
        if not (cases := list(get_cases(format_=format_, version=version))):
            continue
        total += len(cases)
        print(f"{version}/{format_}: {len(cases)} cases")
        if args.ids:
            print("  " + " ".join(cases))

    if not total:
        print("No test cases found.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
