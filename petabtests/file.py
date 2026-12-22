"""Locations of test cases and their solutions."""

import os
from pathlib import Path

import pandas as pd
import yaml

from .C import CASES_DIR, SIMULATION_DFS, SIMULATION_FILES

__all__ = [
    "get_case_dir",
    "load_solution",
    "problem_yaml_name",
    "solution_yaml_name",
    "test_id_str",
]


def get_case_dir(id_: int | str, format_: str, version: str) -> Path:
    """Get the directory of a test case.

    The directory is not checked for existence.
    """
    return CASES_DIR / version / format_ / test_id_str(id_)


def problem_yaml_name(_id: int | str) -> str:
    """Get the name of the problem yaml file."""
    return "_" + test_id_str(_id) + ".yaml"


def solution_yaml_name(_id: int | str) -> str:
    """Get the name of the solution yaml file."""
    return "_" + test_id_str(_id) + "_solution.yaml"


def test_id_str(_id: int | str) -> str:
    """Get the test id as a string."""
    return f"{_id:0>4}"


def load_solution(test_id: int | str, format: str, version: str) -> dict:
    """Load the expected results of a test case.

    Parameters
    ----------
    test_id: Test case ID, e.g., ``1`` or ``"0001"``.
    format: Model format, ``"sbml"`` or ``"pysb"``.
    version: PEtab version, e.g., ``"v2.0.0"``.

    Returns
    -------
    The solution, keyed by the constants in :mod:`petabtests.C`:
    expected chi2 (``CHI2``), log-likelihood (``LLH``), simulation tables
    (``SIMULATION_DFS``), and their tolerances (``TOL_*``).
    For PEtab v2 problems with priors, also the log-prior of each parameter
    (``LOG_PRIOR``) and the unnormalized log-posterior
    (``UNNORM_LOG_POSTERIOR``).
    """
    dir_ = get_case_dir(test_id, format, version=version)

    # load yaml
    yaml_file = solution_yaml_name(test_id)
    with open(os.path.join(dir_, yaml_file)) as f:
        config = yaml.safe_load(f)

    # load data
    simulation_dfs = [
        pd.read_csv(os.path.join(dir_, simulation_file), sep="\t")
        for simulation_file in config[SIMULATION_FILES]
    ]

    config.pop(SIMULATION_FILES)
    config[SIMULATION_DFS] = simulation_dfs

    return config
