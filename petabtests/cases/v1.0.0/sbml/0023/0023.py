from inspect import cleandoc
from pathlib import Path

import pandas as pd
from petab.v1.C import *

from petabtests._create import PetabV1TestCase, antimony_to_sbml_str

DESCRIPTION = cleandoc("""
## Objective

This case tests that initial assignments are evaluated once, at model
initialization for the pre-equilibration condition, and that they are not
re-evaluated for the simulation condition.
This applies to initial assignments to parameters and to species.

The PEtab v1 specification does not address this explicitly.
This case follows the PEtab v2 semantics, where initial assignments are
evaluated once, after the changes of the first period have been applied.

## Model

* `k` is a model parameter (default value `1`) that is changed by the
  condition table.
* `q` is a parameter with the initial assignment `q = 2 * k`.
* `A` is a species with the initial assignment `A = k` and no reactions.
* `B` is a species with initial value `0` and the dynamics
  `dB/dt = kB * (q - B)`, with the estimated parameter `kB = 1`.

Neither `q` nor `A` appear in the condition table.

## Simulation

Pre-equilibration with `k = 3`, then simulation with `k = 5`.
Initial assignments are evaluated with `k = 3`, so `q = 6` and `A = 3`
throughout. `B` starts from its pre-equilibration steady state `6` and stays
there.

Re-evaluating the initial assignments for the simulation condition would
give `q = 10` and `A = 5`.
Ignoring the condition table for initial assignments would give `q = 2` and
`A = 1`.
""")

# problem --------------------------------------------------------------------

sbml_file = Path(__file__).parent / "model.xml"

k_model = 1
k_preeq = 3
k_main = 5

ant_model = f"""
model petab_test_0023
    compartment default_compartment = 1
    k = {k_model}
    q = 2 * k
    species A in default_compartment = k
    species B in default_compartment = 0
    kB = 1
    production_B: -> B; default_compartment * kB * (q - B)
end
"""
sbml_file.write_text(antimony_to_sbml_str(ant_model))

condition_df = pd.DataFrame(
    data={
        CONDITION_ID: ["c_preeq", "c_main"],
        "k": [k_preeq, k_main],
    }
).set_index([CONDITION_ID])

observable_ids = ["obs_q", "obs_a", "obs_b"]
times = [0, 10]
measurement_df = pd.DataFrame(
    data={
        OBSERVABLE_ID: [obs_id for obs_id in observable_ids for _ in times],
        PREEQUILIBRATION_CONDITION_ID: ["c_preeq"] * 6,
        SIMULATION_CONDITION_ID: ["c_main"] * 6,
        TIME: times * 3,
        MEASUREMENT: [1] * 6,
    }
)

observable_df = pd.DataFrame(
    data={
        OBSERVABLE_ID: observable_ids,
        OBSERVABLE_FORMULA: ["q", "A", "B"],
        NOISE_FORMULA: [1] * 3,
    }
).set_index([OBSERVABLE_ID])

parameter_df = pd.DataFrame(
    data={
        PARAMETER_ID: ["kB"],
        PARAMETER_SCALE: [LIN],
        LOWER_BOUND: [0],
        UPPER_BOUND: [10],
        NOMINAL_VALUE: [1],
        ESTIMATE: [1],
    }
).set_index(PARAMETER_ID)

# solutions ------------------------------------------------------------------

q = 2 * k_preeq
expected = {"obs_q": q, "obs_a": k_preeq, "obs_b": q}

simulation_df = measurement_df.copy(deep=True).rename(
    columns={MEASUREMENT: SIMULATION}
)
simulation_df[SIMULATION] = simulation_df[OBSERVABLE_ID].map(expected)

case = PetabV1TestCase(
    id=23,
    brief=(
        "Simulation. Preequilibration. Initial assignments to a parameter "
        "and a species are evaluated once, for the preequilibration "
        "condition."
    ),
    description=DESCRIPTION,
    model=sbml_file,
    condition_dfs=[condition_df],
    observable_dfs=[observable_df],
    measurement_dfs=[measurement_df],
    simulation_dfs=[simulation_df],
    parameter_df=parameter_df,
)
