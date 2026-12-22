"""Constants."""

from pathlib import Path

__all__ = [
    "BASE_DIR",
    "CASES_DIR",
    "CHI2",
    "LLH",
    "LOG_PRIOR",
    "SIMULATION_DFS",
    "SIMULATION_FILES",
    "TOL_CHI2",
    "TOL_LLH",
    "TOL_LOG_PRIOR",
    "TOL_SIMULATIONS",
    "TOL_UNNORM_LOG_POSTERIOR",
    "UNNORM_LOG_POSTERIOR",
]

# paths
BASE_DIR = Path(__file__).parent

CASES_DIR = BASE_DIR / "cases"

# keys of the solution files (see `load_solution`)

LLH = "llh"
CHI2 = "chi2"
LOG_PRIOR = "log_prior"

SIMULATION_DFS = "simulation_dfs"
SIMULATION_FILES = "simulation_files"
UNNORM_LOG_POSTERIOR = "unnorm_log_posterior"
TOL_SIMULATIONS = "tol_simulations"
TOL_CHI2 = "tol_chi2"
TOL_LLH = "tol_llh"
TOL_LOG_PRIOR = "tol_log_prior"
TOL_UNNORM_LOG_POSTERIOR = "tol_unnorm_log_posterior"
