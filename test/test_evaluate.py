import numpy as np
import pandas as pd
import pytest
from petab.v1.C import *

from petabtests import (
    SIMULATION_DFS,
    evaluate_chi2,
    evaluate_llh,
    evaluate_simulations,
    get_cases,
    load_solution,
)


def test_evaluate_chi2():
    assert evaluate_chi2(0.5, 0.5001)
    assert not evaluate_chi2(0.5, 0.501)


def test_evaluate_llh():
    assert evaluate_llh(0.5, 0.5001)
    assert not evaluate_llh(0.5, 0.501)


def test_evaluate_simulations():
    simulations_df = pd.DataFrame(
        data={
            OBSERVABLE_ID: ["obs_a", "obs_a"],
            SIMULATION_CONDITION_ID: ["c0", "c1"],
            TIME: [0, 10],
            SIMULATION: [0.7, 0.1],
        }
    )

    gt_simulations_df = pd.DataFrame(
        data={
            OBSERVABLE_ID: ["obs_a", "obs_a"],
            SIMULATION_CONDITION_ID: ["c0", "c1"],
            TIME: [0, 10],
            SIMULATION: [0.700001, 0.099999],
        }
    )

    assert evaluate_simulations(simulations_df, gt_simulations_df)

    gt_simulations_df = pd.DataFrame(
        data={
            OBSERVABLE_ID: ["obs_a", "obs_a"],
            SIMULATION_CONDITION_ID: ["c0", "c1"],
            TIME: [0, 10],
            SIMULATION: [0.71, 0.099999],
        }
    )

    assert not evaluate_simulations(simulations_df, gt_simulations_df)


def _v1_table(simulations=(0.7, 0.1)):
    return pd.DataFrame(
        data={
            OBSERVABLE_ID: ["obs_a", "obs_a"],
            SIMULATION_CONDITION_ID: ["c0", "c1"],
            TIME: [0, 10],
            SIMULATION: list(simulations),
        }
    )


def test_evaluate_simulations_v2():
    from petab.v2.C import EXPERIMENT_ID

    gt = pd.DataFrame(
        data={
            OBSERVABLE_ID: ["obs_a", "obs_a"],
            EXPERIMENT_ID: ["e0", "e1"],
            TIME: [0, 10],
            SIMULATION: [0.7, 0.1],
        }
    )
    assert evaluate_simulations(gt.assign(**{SIMULATION: [0.7, 0.100001]}), gt)
    assert not evaluate_simulations(gt.assign(**{SIMULATION: [0.7, 0.2]}), gt)
    with pytest.raises(AssertionError, match="do not match"):
        evaluate_simulations(gt.assign(**{EXPERIMENT_ID: ["e0", "e2"]}), gt)


def test_evaluate_simulations_row_order():
    """Rows may be in any order, independent of the index."""
    gt = _v1_table()
    reordered = gt.iloc[::-1].reset_index(drop=True)
    assert evaluate_simulations(reordered, gt)


def test_evaluate_simulations_missing_ids():
    """Missing (NaN) IDs match each other."""
    gt = _v1_table().assign(**{PREEQUILIBRATION_CONDITION_ID: np.nan})
    assert evaluate_simulations(gt.copy(), gt)
    assert not evaluate_simulations(gt.assign(**{SIMULATION: [0.7, 0.2]}), gt)


def test_evaluate_simulations_nan():
    assert not evaluate_simulations(_v1_table([0.7, np.nan]), _v1_table())


def test_evaluate_simulations_size_mismatch():
    gt = _v1_table()
    with pytest.raises(AssertionError, match="Number of simulation tables"):
        evaluate_simulations([gt], [gt, _v1_table([1, 2])])
    with pytest.raises(AssertionError, match="Number of simulations"):
        evaluate_simulations(gt.iloc[:1], gt)


@pytest.mark.parametrize(
    "format_,version",
    [("sbml", "v1.0.0"), ("sbml", "v2.0.0"), ("pysb", "v2.0.0")],
)
def test_evaluate_all_solutions(format_, version):
    """Each solution matches itself, and not a perturbed copy of itself."""
    cases = list(get_cases(format_=format_, version=version))
    assert cases
    for case in cases:
        gt_dfs = load_solution(case, format_, version=version)[SIMULATION_DFS]
        assert evaluate_simulations([df.copy() for df in gt_dfs], gt_dfs)
        perturbed = [
            df.assign(**{SIMULATION: df[SIMULATION] + 1}) for df in gt_dfs
        ]
        assert not evaluate_simulations(perturbed, gt_dfs)
