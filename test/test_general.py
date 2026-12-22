import os
import subprocess
import sys

import pytest

import petabtests


def test_cases_dir_exists():
    assert os.path.isdir(petabtests.BASE_DIR)
    assert os.path.isdir(petabtests.CASES_DIR)
    assert os.path.isdir(
        petabtests.get_cases_dir(format_="sbml", version="v1.0.0")
    )
    assert os.path.isdir(
        petabtests.get_cases_dir(format_="sbml", version="v2.0.0")
    )
    assert os.path.isdir(
        petabtests.get_cases_dir(format_="pysb", version="v2.0.0")
    )


@pytest.mark.parametrize(
    "format_,version",
    [
        ("sbml", "v2.0.0"),
        ("pysb", "v2.0.0"),
    ],
)
def test_lint_all_v2_cases(format_, version):
    """Regression test: all v2 test cases must pass PEtab linting."""
    from petab.v2.lint import lint_problem

    cases_dir = petabtests.get_cases_dir(format_=format_, version=version)
    cases = sorted(
        f.name
        for f in os.scandir(cases_dir)
        if f.is_dir() and f.name.isdigit()
    )
    assert cases, f"No cases found in {cases_dir}"

    failures = {}
    for case_id in cases:
        yaml_path = cases_dir / case_id / f"_{case_id}.yaml"
        if not yaml_path.exists():
            continue
        results = lint_problem(yaml_path)
        if results:
            failures[case_id] = [str(r) for r in results]

    assert not failures, (
        "Linting failed for the following test cases:\n"
        + "\n".join(
            f"  {case_id}: {'; '.join(errs)}"
            for case_id, errs in sorted(failures.items())
        )
    )


def test_get_case_dir_no_side_effects():
    """Looking up a non-existing case doesn't create its directory."""
    case_dir = petabtests.get_case_dir(9999, format_="sbml", version="v1.0.0")
    assert case_dir.name == "9999"
    assert not case_dir.exists()


def test_main(capsys):
    from petabtests.__main__ import main

    assert main(["--ids"]) == 0
    out = capsys.readouterr().out
    for format_, version in [
        ("sbml", "v1.0.0"),
        ("sbml", "v2.0.0"),
        ("pysb", "v2.0.0"),
    ]:
        cases = list(petabtests.get_cases(format_=format_, version=version))
        assert cases
        assert f"{version}/{format_}: {len(cases)} cases" in out
        assert " ".join(cases) in out


def test_main_no_cases(monkeypatch, tmp_path, capsys):
    from petabtests import core
    from petabtests.__main__ import main

    monkeypatch.setattr(core, "CASES_DIR", tmp_path)
    assert main([]) == 1
    assert "No test cases found." in capsys.readouterr().err


def test_main_module():
    res = subprocess.run(
        [sys.executable, "-m", "petabtests"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "v2.0.0/sbml:" in res.stdout
