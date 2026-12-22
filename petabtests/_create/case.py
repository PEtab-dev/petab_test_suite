"""Definition and writing of test cases."""

from __future__ import annotations

import contextlib
import importlib
import logging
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

from ..C import (
    CHI2,
    LLH,
    LOG_PRIOR,
    SIMULATION_FILES,
    TOL_CHI2,
    TOL_LLH,
    TOL_LOG_PRIOR,
    TOL_SIMULATIONS,
    TOL_UNNORM_LOG_POSTERIOR,
    UNNORM_LOG_POSTERIOR,
)
from ..file import (
    get_case_dir,
    problem_yaml_name,
    solution_yaml_name,
    test_id_str,
)
from .antimony import AntimonyModel

logger = logging.getLogger("petab_test_suite")


@dataclass
class _PetabTestCase:
    """Base class for PEtab test cases of a specific PEtab version."""

    id: int
    brief: str
    description: str
    model: Path | str | AntimonyModel | list[Path | str | AntimonyModel]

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
            with cls._context():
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
    def _context(cls) -> contextlib.AbstractContextManager:
        """Context for importing and writing the test case."""
        return contextlib.nullcontext()

    def write(self, version: str, format_: str) -> None:
        """Write the PEtab problem and the solution to files."""
        if version != self.version:
            raise ValueError(
                f"Cannot write a {type(self).__name__} as PEtab {version}."
            )
        with self._context():
            self._write(format_)

    def _write(self, format_: str) -> None:
        self.write_problem(format_=format_)

        args = self._calculate_args()
        simulation_dfs = args[1]
        llh = self._calculate.calculate_llh(*args)
        yaml_path = self._case_dir(format_) / problem_yaml_name(self.id)
        write_solution(
            test_id=self.id,
            simulation_dfs=simulation_dfs,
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
        """Copy or write the models to ``_model[i].{xml,py}``.

        Model files are copied, Antimony models are converted to SBML.
        Returns the names of the written model files.
        """
        suffix = ".xml" if format_ == "sbml" else ".py"
        models = (
            [self.model]
            if isinstance(self.model, Path | str | AntimonyModel)
            else self.model
        )
        copied_model_files = []
        for i_model, model in enumerate(models):
            if len(models) == 1:
                copied_model_file = f"_model{suffix}"
            else:
                copied_model_file = f"_model{i_model}{suffix}"
            if isinstance(model, AntimonyModel):
                if format_ != "sbml":
                    raise ValueError("Antimony models require format sbml.")
                (dir_ / copied_model_file).write_text(model.to_sbml_str())
            else:
                with contextlib.suppress(SameFileError):
                    copyfile(dir_ / model, dir_ / copied_model_file)
            copied_model_files.append(copied_model_file)
        return copied_model_files

    def _calculate_args(self) -> tuple:
        """Get the measurement, simulation, observable and parameter tables.

        These are the arguments for `calculate_chi2` and `calculate_llh`.
        """
        raise NotImplementedError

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

    condition_dfs: list[pd.DataFrame]
    observable_dfs: list[pd.DataFrame]
    measurement_dfs: list[pd.DataFrame]
    simulation_dfs: list[pd.DataFrame]
    parameter_df: pd.DataFrame

    version: ClassVar[str] = "v1.0.0"
    _calculate: ClassVar[ModuleType] = calculate_v1

    def _calculate_args(self) -> tuple:
        return (
            _as_list(self.measurement_dfs),
            _as_list(self.simulation_dfs),
            _as_list(self.observable_dfs),
            self.parameter_df,
        )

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

    problem: v2.Problem
    simulation_df: pd.DataFrame

    version: ClassVar[str] = "v2.0.0"
    _calculate: ClassVar[ModuleType] = calculate_v2

    @classmethod
    def _context(cls) -> contextlib.AbstractContextManager:
        return v2.option_context(table_columns="non_empty")

    def _calculate_args(self) -> tuple:
        return (
            [self.problem.measurement_df],
            [self.simulation_df],
            [self.problem.observable_df],
            self.problem.parameter_df,
        )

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
            C2.MAPPING_FILES: [],
        }
        problem = self.problem
        for name, writer, tables, config_key in (
            (
                "parameters",
                v2.write_parameter_df,
                problem.parameter_tables,
                C2.PARAMETER_FILES,
            ),
            (
                "conditions",
                v2.write_condition_df,
                problem.condition_tables,
                C2.CONDITION_FILES,
            ),
            (
                "observables",
                v2.write_observable_df,
                problem.observable_tables,
                C2.OBSERVABLE_FILES,
            ),
            (
                "measurements",
                v2.write_measurement_df,
                problem.measurement_tables,
                C2.MEASUREMENT_FILES,
            ),
            (
                "experiments",
                v2.write_experiment_df,
                problem.experiment_tables,
                C2.EXPERIMENT_FILES,
            ),
            (
                "mapping",
                v2.write_mapping_df,
                problem.mapping_tables,
                C2.MAPPING_FILES,
            ),
        ):
            dfs = [table.to_df() for table in tables]
            if name == "observables":
                dfs = [_drop_default_noise_distribution(df) for df in dfs]
            _write_dfs_to_files(
                dir_,
                name,
                writer,
                dfs,
                config[config_key],
                skip_empty=True,
            )

        if not config[C2.MAPPING_FILES]:
            # optional
            del config[C2.MAPPING_FILES]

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


def _drop_default_noise_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Drop the optional noise distribution column if all values are normal.

    This way, most cases also test the default noise distribution.
    """
    if (
        C2.NOISE_DISTRIBUTION in df
        and (df[C2.NOISE_DISTRIBUTION] == C2.NORMAL).all()
    ):
        return df.drop(columns=C2.NOISE_DISTRIBUTION)
    return df


def _as_list(
    dfs: pd.DataFrame | list[pd.DataFrame],
) -> list[pd.DataFrame]:
    """Wrap a single data frame in a list."""
    return [dfs] if isinstance(dfs, pd.DataFrame) else dfs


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
    with open(dir_ / yaml_file, "w") as outfile:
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
