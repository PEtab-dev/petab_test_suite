"""Generation of the test case files."""

import importlib.util
import itertools
import logging
import os

from ..core import get_cases, get_cases_dir, test_formats, test_versions
from ..file import get_case_dir, test_id_str
from .case import PetabV1TestCase, PetabV2TestCase, write_info

logger = logging.getLogger("petab_test_suite")

_CASE_CLASSES = {
    PetabV1TestCase.version: PetabV1TestCase,
    PetabV2TestCase.version: PetabV2TestCase,
}
assert tuple(_CASE_CLASSES) == test_versions


def create_all():
    """Create all test files."""
    _check_dependencies()
    for version, format_ in itertools.product(test_versions, test_formats):
        case_list = get_cases(format_=format_, version=version)
        if not case_list:
            continue

        # Table of contents markdown string for the current format x version
        #  directory README
        toc = ""

        for case_id in case_list:
            case = _load_case(format_=format_, version=version, id_=case_id)
            id_str = test_id_str(case.id)
            toc += f"# [{id_str}]({id_str}/)\n\n{case.brief}\n\n"
            _write_case(case, format_=format_, version=version)

        toc_path = (
            get_cases_dir(format_=format_, version=version) / "README.md"
        )
        with open(toc_path, "w") as f:
            f.write(toc)


def create_case(format_: str, version: str, id_: str) -> None:
    """Create a single test case."""
    case = _load_case(format_=format_, version=version, id_=id_)
    _write_case(case, format_=format_, version=version)


def _load_case(
    format_: str, version: str, id_: str
) -> PetabV1TestCase | PetabV2TestCase:
    """Load the definition of a test case."""
    try:
        case_class = _CASE_CLASSES[version]
    except KeyError:
        raise NotImplementedError(f"Unknown PEtab version {version}") from None
    case_dir = get_case_dir(format_=format_, version=version, id_=id_)
    return case_class.load(case_dir, id_)


def _check_dependencies() -> None:
    """Check that the dependencies for creating test cases are installed."""
    if missing := [
        module
        for module in ("antimony", "pysb")
        if importlib.util.find_spec(module) is None
    ]:
        raise ModuleNotFoundError(
            f"Creating test cases requires {', '.join(missing)}. "
            "Install `petabtests[create]`."
        )


def _write_case(
    case: PetabV1TestCase | PetabV2TestCase, format_: str, version: str
) -> None:
    """Write all files of a test case."""
    logger.info(f"Writing case {version}/{format_} {test_id_str(case.id)}")
    write_info(case, format_, version=version)
    case.write(format_=format_, version=version)


def clear() -> None:
    """Clear all model folders."""
    for version, format_ in itertools.product(test_versions, test_formats):
        case_list = get_cases(format_=format_, version=version)

        for case_id in case_list:
            case_dir = get_case_dir(
                format_=format_, version=version, id_=case_id
            )

            for file_ in os.scandir(case_dir):
                if file_.name.startswith("_") and not file_.is_dir():
                    os.remove(file_.path)


def _cli_create():
    """`petabtests_create` entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Create PEtab test cases.")
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Verbose output."
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING
    )

    create_all()
