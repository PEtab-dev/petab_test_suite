import subprocess
import sys

import numpy as np
import pytest

from petabtests import LLH, LOG_PRIOR, load_solution
from petabtests._create import create_all, create_case
from petabtests.C import CASES_DIR


def test_check_cases_up_to_date():
    sys.path.insert(0, CASES_DIR)
    create_all()
    res = subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            CASES_DIR,
        ],
        capture_output=True,
        check=False,
    )
    has_changes = res.returncode
    assert not has_changes, res.stdout.decode()


def test_create_case():
    """Test creating a single test case.

    Mostly for debugging purposes.
    """
    format_ = "sbml"
    version = "v2.0.0"
    id_ = "0022"
    create_case(format_=format_, version=version, id_=id_)


def _v2_case(observable_formula: str):
    """A minimal PEtab v2 test case using the default SBML model."""
    from petab.v2 import Problem
    from petab.v2.C import MEASUREMENT, SIMULATION
    from petab.v2.core import Measurement, Observable, Parameter

    from petabtests._create import DEFAULT_SBML_FILE, PetabV2TestCase

    problem = Problem()
    problem += Observable(
        id="obs_a", formula=observable_formula, noise_formula=1
    )
    problem += Measurement(observable_id="obs_a", time=0, measurement=1)
    for parameter_id, value in {
        "a0": 1,
        "b0": 0,
        "k1": 0.8,
        "k2": 0.6,
    }.items():
        problem += Parameter(id=parameter_id, lb=0, ub=10, nominal_value=value)
    simulation_df = problem.measurement_df.rename(
        columns={MEASUREMENT: SIMULATION}
    )
    return PetabV2TestCase(
        id=1,
        problem=problem,
        brief="",
        description="",
        model=DEFAULT_SBML_FILE,
        simulation_df=simulation_df,
    )


@pytest.fixture
def cases_dir(tmp_path, monkeypatch):
    """Write test cases to a temporary directory."""
    from petabtests import file

    monkeypatch.setattr(file, "CASES_DIR", tmp_path)
    (tmp_path / "v2.0.0" / "sbml" / "0001").mkdir(parents=True)
    return tmp_path


def test_write_v2(cases_dir):
    _v2_case("A").write(version="v2.0.0", format_="sbml")
    solution = load_solution(1, "sbml", version="v2.0.0")
    assert solution[LLH] == pytest.approx(-0.5 * np.log(2 * np.pi))
    # no priors -> maximum likelihood objective
    assert LOG_PRIOR not in solution
    assert (cases_dir / "v2.0.0" / "sbml" / "0001" / "_model.xml").is_file()


def test_write_invalid_v2(cases_dir):
    """Invalid v2 problems are an error, not only logged."""
    with pytest.raises(RuntimeError, match="Invalid PEtab problem"):
        _v2_case("undefined_symbol").write(version="v2.0.0", format_="sbml")


def test_load_checks(tmp_path):
    from petabtests._create import PetabV1TestCase, PetabV2TestCase

    case_dir = tmp_path / "0007"
    case_dir.mkdir()
    (case_dir / "0007.py").write_text(
        "from petabtests._create import PetabV2TestCase\n"
        "case = PetabV2TestCase(*range(6))\n"
    )
    with pytest.raises(TypeError, match="expected a PetabV1TestCase"):
        PetabV1TestCase.load(case_dir, "0007")
    with pytest.raises(ValueError, match="has ID 0, expected 0007"):
        PetabV2TestCase.load(case_dir, "0007")
    assert str(case_dir) not in sys.path
    assert "0007" not in sys.modules


def test_create_requires_extra(monkeypatch):
    import importlib.util

    from petabtests._create.generate import create_all

    find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *args: None if name == "pysb" else find_spec(name, *args),
    )
    with pytest.raises(ModuleNotFoundError, match=r"petabtests\[create\]"):
        create_all()
