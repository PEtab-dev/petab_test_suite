import numpy as np
import pandas as pd

__all__ = [
    "absolute_simulations_distance_for_array",
    "absolute_simulations_distance_for_table",
    "absolute_simulations_distance_for_tables",
    "evaluate_chi2",
    "evaluate_llh",
    "evaluate_simulations",
]


def evaluate_chi2(chi2: float, gt_chi2: float, tol: float = 1e-3):
    """Evaluate whether chi square values match."""
    if chi2 is None:
        return False
    return abs(chi2 - gt_chi2) < tol


def evaluate_llh(llh: float, gt_llh: float, tol: float = 1e-3):
    """Evaluate whether log likelihoods match."""
    if llh is None:
        return False
    return abs(llh - gt_llh) < tol


def evaluate_simulations(
    simulation_dfs: list[pd.DataFrame] | pd.DataFrame,
    gt_simulation_dfs: list[pd.DataFrame] | pd.DataFrame,
    tol: float = 1e-3,
):
    """Evaluate whether simulations match."""
    return (
        absolute_simulations_distance_for_tables(
            simulation_dfs, gt_simulation_dfs
        )
        < tol
    )


def absolute_simulations_distance_for_tables(
    simulation_dfs: list[pd.DataFrame] | pd.DataFrame,
    gt_simulation_dfs: list[pd.DataFrame] | pd.DataFrame,
):
    """Compute absolute normalized distance between simulations.

    Parameters
    ----------
    simulation_dfs: PEtab simulation tables proposed by the tool under review.
    gt_simulation_dfs: Ground truth simulation tables.

    Returns
    -------
    distance: The normalized absolute distance.
    """
    # convenience
    if isinstance(simulation_dfs, pd.DataFrame):
        simulation_dfs = [simulation_dfs]
    if isinstance(gt_simulation_dfs, pd.DataFrame):
        gt_simulation_dfs = [gt_simulation_dfs]

    if len(simulation_dfs) != len(gt_simulation_dfs):
        raise AssertionError(
            f"Number of simulation tables ({len(simulation_dfs)}) does not "
            f"match the expected number ({len(gt_simulation_dfs)})."
        )
    if not gt_simulation_dfs:
        raise ValueError("No simulation tables provided.")

    distances = [
        absolute_simulations_distance_for_table(
            simulation_df, gt_simulation_df
        )
        for simulation_df, gt_simulation_df in zip(
            simulation_dfs, gt_simulation_dfs, strict=True
        )
    ]

    distance = sum(distances) / len(distances)
    return distance


def absolute_simulations_distance_for_table(
    simulations: pd.DataFrame, gt_simulations: pd.DataFrame
):
    """Compute absolute normalized distance between simulations."""
    from petab.v1.C import (
        OBSERVABLE_ID,
        PREEQUILIBRATION_CONDITION_ID,
        SIMULATION,
        SIMULATION_CONDITION_ID,
        TIME,
    )
    from petab.v2.C import EXPERIMENT_ID

    # check if we have a petab v1 or v2 file
    if (
        SIMULATION_CONDITION_ID in simulations
        and EXPERIMENT_ID not in simulations
    ):
        # v1
        # grouping columns
        grouping_cols = [OBSERVABLE_ID, SIMULATION_CONDITION_ID, TIME]
        if PREEQUILIBRATION_CONDITION_ID in simulations:
            grouping_cols.append(PREEQUILIBRATION_CONDITION_ID)
    elif (
        EXPERIMENT_ID in simulations
        and SIMULATION_CONDITION_ID not in simulations
    ):
        # v2
        # grouping columns
        grouping_cols = [OBSERVABLE_ID, EXPERIMENT_ID, TIME]
    else:
        raise AssertionError("Unable to determine PEtab version.")

    simulations = _normalize_simulation_table(simulations, grouping_cols)
    gt_simulations = _normalize_simulation_table(gt_simulations, grouping_cols)

    # check if equal grouping is applied
    if len(simulations) != len(gt_simulations):
        raise AssertionError(
            f"Number of simulations ({len(simulations)}) does not match the "
            f"expected number ({len(gt_simulations)})."
        )
    for col in grouping_cols:
        vals, gt_vals = (
            simulations[col].to_numpy(),
            gt_simulations[col].to_numpy(),
        )
        if col == TIME:
            matches = np.isclose(vals, gt_vals).all()
        else:
            matches = (vals == gt_vals).all()
        if not matches:
            raise AssertionError("Simulation dataframes do not match.")

    # compute distance
    return absolute_simulations_distance_for_array(
        simulations[SIMULATION].to_numpy(dtype=float),
        gt_simulations[SIMULATION].to_numpy(dtype=float),
    )


def _normalize_simulation_table(
    df: pd.DataFrame, grouping_cols: list[str]
) -> pd.DataFrame:
    """Restrict a simulation table to the relevant columns and sort it.

    IDs are converted to strings, with missing values as empty strings
    (nan != nan), and time to float. Rows are sorted by the grouping columns
    and then by simulation, so that both tables are matched in the same way.
    """
    from petab.v1.C import SIMULATION, TIME

    df = df[[*grouping_cols, SIMULATION]].copy()
    for col in grouping_cols:
        if col == TIME:
            df[col] = df[col].astype(float)
        else:
            df[col] = df[col].map(lambda x: "" if pd.isna(x) else str(x))
    df[SIMULATION] = df[SIMULATION].astype(float)
    return df.sort_values(by=[*grouping_cols, SIMULATION]).reset_index(
        drop=True
    )


def absolute_simulations_distance_for_array(
    simulations: np.ndarray, gt_simulations: np.ndarray
):
    """Compute absolute normalized distance between simulations."""
    return np.abs(simulations - gt_simulations).sum() / len(simulations)
