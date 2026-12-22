"""File input and output."""

from __future__ import annotations

import contextlib
import importlib
import logging
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from math import log
from pathlib import Path
from shutil import SameFileError, copyfile
from types import ModuleType
from typing import ClassVar, Self

import pandas as pd
import petab.v1.C as C1
import petab.v2.C as C2
import yaml
from petab import v1, v2
from petab.v1 import calculate as calculate_v1
from petab.v1.lint import lint_problem as lint_problem_v1
from petab.v2 import calculate as calculate_v2
from petab.v2.lint import lint_problem as lint_problem_v2

from .C import *

logger = logging.getLogger("petab_test_suite")


__all__ = [
    "PetabV1TestCase",
    "PetabV2TestCase",
    "get_case_dir",
    "load_solution",
    "problem_yaml_name",
    "solution_yaml_name",
    "test_id_str",
    "write_info",
    "write_solution",
]


@dataclass
class _PetabTestCase:
    """Base class for PEtab test cases of a specific PEtab version."""

    id: int
    brief: str
    description: str
    model: Path | str | list[Path | str]
    condition_dfs: list[pd.DataFrame]
    observable_dfs: list[pd.DataFrame]
    measurement_dfs: list[pd.DataFrame]
    simulation_dfs: list[pd.DataFrame]
    parameter_df: pd.DataFrame

    #: The name of the PEtab version directory, e.g., "v1.0.0".
    version: ClassVar[str]
    #: The `petab.v1.calculate` or `petab.v2.calculate` module.
    _calculate: ClassVar[ModuleType]

    @classmethod
    def load(cls, case_dir: Path, case_id: str) -> Self:
        """Load a test case definition module.

        The module ``{case_dir}/{case_id}.py`` must define the test case as
        the module-level variable ``case``.
        """
        sys.path.append(str(case_dir))
        try:
            with cls._import_context():
                case_module = importlib.import_module(case_id)
        finally:
            sys.path.remove(str(case_dir))
            sys.modules.pop(case_id, None)

        case = case_module.case
        if not isinstance(case, cls):
            raise TypeError(
                f"Test case {case_dir} is a {type(case).__name__}, "
                f"expected a {cls.__name__}."
            )
        if test_id_str(case.id) != test_id_str(case_id):
            raise ValueError(
                f"Test case {case_dir} has ID {case.id}, expected {case_id}."
            )
        return case

    @classmethod
    def _import_context(cls) -> contextlib.AbstractContextManager:
        """Context for importing the test case definition module."""
        return contextlib.nullcontext()

    def write(self, version: str, format_: str) -> None:
        """Write the PEtab problem and the solution to files."""
        if version != self.version:
            raise ValueError(
                f"Cannot write a {type(self).__name__} as PEtab {version}."
            )
        self.write_problem(format_=format_)

        args = (
            self.measurement_dfs,
            self.simulation_dfs,
            self.observable_dfs,
            self.parameter_df,
        )
        llh = self._calculate.calculate_llh(*args)
        yaml_path = self._case_dir(format_) / problem_yaml_name(self.id)
        write_solution(
            test_id=self.id,
            simulation_dfs=self.simulation_dfs,
            chi2=self._calculate.calculate_chi2(*args),
            llh=llh,
            version=self.version,
            format_=format_,
            **self._solution_extras(yaml_path, llh),
        )

    def write_problem(self, format_: str = "sbml") -> None:
        """Write the PEtab problem to files and validate it.

        Parameters
        ----------
        format_: Model format (sbml or pysb)
        """
        dir_ = self._case_dir(format_)
        model_files = self._copy_models(dir_, format_)
        config = self._write_tables(dir_, format_, model_files)

        yaml_path = dir_ / problem_yaml_name(self.id)
        with open(yaml_path, "w") as outfile:
            yaml.dump(config, outfile, default_flow_style=False)

        self._lint(yaml_path)

    def _case_dir(self, format_: str) -> Path:
        return get_case_dir(id_=self.id, format_=format_, version=self.version)

    def _copy_models(self, dir_: Path, format_: str) -> list[str]:
        """Copy the model files to ``_model[i].{xml,py}``.

        Returns the names of the copied model files.
        """
        suffix = ".xml" if format_ == "sbml" else ".py"
        model_files = (
            [self.model] if isinstance(self.model, Path | str) else self.model
        )
        copied_model_files = []
        for i_model, model_file in enumerate(model_files):
            if len(model_files) == 1:
                copied_model_file = f"_model{suffix}"
            else:
                copied_model_file = f"_model{i_model}{suffix}"
            with contextlib.suppress(SameFileError):
                copyfile(dir_ / model_file, dir_ / copied_model_file)
            copied_model_files.append(copied_model_file)
        return copied_model_files

    def _write_tables(
        self, dir_: Path, format_: str, model_files: list[str]
    ) -> dict:
        """Write the PEtab tables.

        Returns the PEtab problem configuration.
        """
        raise NotImplementedError

    def _lint(self, yaml_path: Path) -> None:
        """Validate the written PEtab problem."""
        raise NotImplementedError

    def _solution_extras(self, yaml_path: Path, llh: float) -> dict:
        """Get additional arguments for `write_solution`."""
        return {}


@dataclass
class PetabV1TestCase(_PetabTestCase):
    """A PEtab v1 test case"""

    version: ClassVar[str] = "v1.0.0"
    _calculate: ClassVar[ModuleType] = calculate_v1

    def _write_tables(
        self, dir_: Path, format_: str, model_files: list[str]
    ) -> dict:
        problem_config = {
            C1.SBML_FILES: model_files,
            C1.CONDITION_FILES: [],
            C1.MEASUREMENT_FILES: [],
            C1.OBSERVABLE_FILES: [],
        }
        config = {
            C1.FORMAT_VERSION: 1,
            C1.PROBLEMS: [problem_config],
            C1.PARAMETER_FILE: "_parameters.tsv",
        }
        v1.write_parameter_df(
            self.parameter_df, dir_ / config[C1.PARAMETER_FILE]
        )
        for name, writer, dfs, config_key in (
            (
                "conditions",
                v1.write_condition_df,
                self.condition_dfs,
                C1.CONDITION_FILES,
            ),
            (
                "observables",
                v1.write_observable_df,
                self.observable_dfs,
                C1.OBSERVABLE_FILES,
            ),
            (
                "measurements",
                v1.write_measurement_df,
                self.measurement_dfs,
                C1.MEASUREMENT_FILES,
            ),
        ):
            _write_dfs_to_files(
                dir_, name, writer, _as_list(dfs), problem_config[config_key]
            )

        v1.validate(config, path_prefix=dir_)
        return config

    def _lint(self, yaml_path: Path) -> None:
        problem = v1.Problem.from_yaml(yaml_path)
        if lint_problem_v1(problem):
            raise RuntimeError(
                f"Invalid PEtab problem generated: {yaml_path}. "
                "See messages above."
            )


@dataclass
class PetabV2TestCase(_PetabTestCase):
    """A PEtab v2 test case"""

    mapping_df: pd.DataFrame = None
    experiment_dfs: list[pd.DataFrame] = None

    version: ClassVar[str] = "v2.0.0"
    _calculate: ClassVar[ModuleType] = calculate_v2

    @staticmethod
    def from_problem(
        id: int,
        problem: v2.Problem,
        model: Path,
        brief: str,
        description: str,
        simulation_df: pd.DataFrame,
    ) -> PetabV2TestCase:
        """Create a PEtab test case from a PEtab problem."""
        return PetabV2TestCase(
            id=id,
            brief=brief,
            description=description,
            model=model,
            experiment_dfs=[df]
            if (df := problem.experiment_df) is not None and not df.empty
            else [],
            condition_dfs=[df]
            if (df := problem.condition_df) is not None and not df.empty
            else [],
            observable_dfs=[df]
            if not (df := problem.observable_df).empty
            else [],
            measurement_dfs=[df]
            if not (df := problem.measurement_df).empty
            else [],
            simulation_dfs=[simulation_df],
            mapping_df=df
            if (df := problem.mapping_df) is not None and not df.empty
            else None,
            parameter_df=problem.parameter_df,
        )

    @classmethod
    def _import_context(cls) -> contextlib.AbstractContextManager:
        return v2.option_context(table_columns="non_empty")

    def _write_tables(
        self, dir_: Path, format_: str, model_files: list[str]
    ) -> dict:
        config = {
            C2.FORMAT_VERSION: self.version[1:],
            C2.MODEL_FILES: {
                f"model_{i_model}": {
                    C2.MODEL_LANGUAGE: format_,
                    C2.MODEL_LOCATION: model_file,
                }
                for i_model, model_file in enumerate(model_files)
            },
            C2.PARAMETER_FILES: [],
            C2.CONDITION_FILES: [],
            C2.MEASUREMENT_FILES: [],
            C2.OBSERVABLE_FILES: [],
            C2.EXPERIMENT_FILES: [],
        }
        for name, writer, dfs, config_key, skip_empty in (
            (
                "parameters",
                v2.write_parameter_df,
                [self.parameter_df],
                C2.PARAMETER_FILES,
                False,
            ),
            (
                "conditions",
                v2.write_condition_df,
                self.condition_dfs,
                C2.CONDITION_FILES,
                True,
            ),
            (
                "observables",
                v2.write_observable_df,
                self.observable_dfs,
                C2.OBSERVABLE_FILES,
                False,
            ),
            (
                "measurements",
                v2.write_measurement_df,
                self.measurement_dfs,
                C2.MEASUREMENT_FILES,
                False,
            ),
            (
                "experiments",
                v2.write_experiment_df,
                self.experiment_dfs,
                C2.EXPERIMENT_FILES,
                False,
            ),
        ):
            if dfs is None:
                continue
            _write_dfs_to_files(
                dir_,
                name,
                writer,
                _as_list(dfs),
                config[config_key],
                skip_empty=skip_empty,
            )

        if self.mapping_df is not None:
            mappings_file = "_mapping.tsv"
            v2.write_mapping_df(self.mapping_df, dir_ / mappings_file)
            config[C2.MAPPING_FILES] = [mappings_file]

        return config

    def _lint(self, yaml_path: Path) -> None:
        if validation_results := lint_problem_v2(yaml_path):
            validation_results.log(logger=logger)
            if validation_results.has_errors():
                raise RuntimeError(
                    f"Invalid PEtab problem generated: {yaml_path}. "
                    "See messages above."
                )

    def _solution_extras(self, yaml_path: Path, llh: float) -> dict:
        """Get the log-prior and the unnormalized log-posterior."""
        problem = v2.Problem.from_yaml(yaml_path)
        if problem.has_ml_objective:
            return {}

        nominal_values = {p.id: p.nominal_value for p in problem.parameters}
        log_prior = {
            parameter_id: log(float(prior.pdf(nominal_values[parameter_id])))
            for parameter_id, prior in problem.get_priors().items()
        }
        return {
            "log_prior": log_prior,
            "unnorm_log_posterior": llh + sum(log_prior.values()),
        }


def _as_list(
    dfs: pd.DataFrame | list[pd.DataFrame],
) -> list[pd.DataFrame]:
    """Wrap a single data frame in a list."""
    return [dfs] if isinstance(dfs, pd.DataFrame) else dfs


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


def write_info(
    case: PetabV1TestCase | PetabV2TestCase, format_: str, version: str
) -> None:
    """Write test info markdown file"""
    # id to string
    dir_ = get_case_dir(id_=case.id, format_=format_, version=version)
    id_str = test_id_str(case.id)
    filename = dir_ / "README.md"
    with open(filename, "w") as f:
        f.write(f"# PEtab test case {id_str}\n\n")
        f.write(case.description)
        f.write("\n")


def write_solution(
    test_id: int,
    simulation_dfs: list[pd.DataFrame] | pd.DataFrame,
    chi2: float,
    llh: float,
    version: str,
    format_: str = "sbml",
    tol_simulations: float = 1e-3,
    tol_chi2: float = 1e-3,
    tol_llh: float = 1e-3,
    log_prior: dict[str, float] | None = None,
    unnorm_log_posterior: float | None = None,
):
    """Write solution to files.

    Parameters
    ----------
    test_id: Identifier of the test.
    simulation_dfs: PEtab simulation tables.
    chi2: True chi square value.
    llh: True log likelihood value.
    format_: Model format (SBML/PySB)
    """

    if isinstance(simulation_dfs, pd.DataFrame):
        simulation_dfs = [simulation_dfs]

    # id to string
    dir_ = get_case_dir(id_=test_id, format_=format_, version=version)

    # solution yaml
    config = {
        SIMULATION_FILES: [],
        # round to 14 significant digits, as the last 0 tend to be different
        #  across different systems. avoid repeated modifications of otherwise
        #  unrelated test cases
        CHI2: round(float(chi2), 14),
        LLH: round(float(llh), 14),
        TOL_SIMULATIONS: float(tol_simulations),
        TOL_CHI2: float(tol_chi2),
        TOL_LLH: float(tol_llh),
    }
    if log_prior is not None:
        config[LOG_PRIOR] = {
            k: round(float(v), 14) for k, v in log_prior.items()
        }
        config[TOL_LOG_PRIOR] = 1e-14
    if unnorm_log_posterior is not None:
        config[UNNORM_LOG_POSTERIOR] = unnorm_log_posterior
        config[TOL_UNNORM_LOG_POSTERIOR] = float(tol_llh)

    # write simulations
    _write_dfs_to_files(
        dir_,
        "simulations",
        v1.write_measurement_df,
        simulation_dfs,
        config[SIMULATION_FILES],
    )

    # write yaml
    yaml_file = solution_yaml_name(test_id)
    with open(os.path.join(dir_, yaml_file), "w") as outfile:
        yaml.safe_dump(config, outfile, default_flow_style=False)


def _write_dfs_to_files(
    dir_: Path | str,
    name: str,
    writer: Callable,
    dfs: list[pd.DataFrame],
    config_list: list[str] | None = None,
    skip_empty: bool = False,
):
    """Write data frames to files and add them to config."""
    dfs = [
        df for df in dfs if df is not None and (not skip_empty or not df.empty)
    ]
    for idx, df in enumerate(dfs):
        if len(dfs) == 1:
            idx = ""
        fname = f"_{name}{idx}.tsv"
        writer(df, Path(dir_, fname))
        if config_list is not None:
            config_list.append(fname)


def load_solution(test_id: int | str, format: str, version: str):
    dir_ = get_case_dir(test_id, format, version=version)

    # load yaml
    yaml_file = solution_yaml_name(test_id)
    with open(os.path.join(dir_, yaml_file)) as f:
        config = yaml.full_load(f)

    # load data
    simulation_dfs = [
        pd.read_csv(os.path.join(dir_, simulation_file), sep="\t")
        for simulation_file in config[SIMULATION_FILES]
    ]

    config.pop(SIMULATION_FILES)
    config[SIMULATION_DFS] = simulation_dfs

    return config
