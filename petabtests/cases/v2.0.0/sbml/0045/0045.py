from inspect import cleandoc
from math import exp
from pathlib import Path

from petab.v2 import Problem
from petab.v2.C import *

from petabtests._create import PetabV2TestCase, antimony_to_sbml_str

DESCRIPTION = cleandoc("""
## Objective

This case tests that initial assignments are evaluated once, at model
initialization, after the changes of the first period have been applied,
and that they are not re-evaluated in later periods.
This applies to initial assignments to parameters and to species.
It also tests that a condition that sets the target of an initial assignment
replaces the initial assignment.

## Model

* `k` is a model parameter (default value `1`) that is changed by the
  condition table.
* `q` is a parameter with the initial assignment `q = 2 * k`.
* `A` is a species with the initial assignment `A = k` and no reactions.
* `B` is a species with initial value `0` and the dynamics
  `dB/dt = kB * (q - B)`, with the estimated parameter `kB = 1`.

`q` appears in the condition table only in experiment `e_override`, `A`
not at all.

## Experiments

`e_preeq`: pre-equilibration with `k = 3`, then simulation with `k = 5`.
Initial assignments are evaluated with `k = 3`, so `q = 6` and `A = 3`
throughout. `B` starts from its pre-equilibration steady state `6` and stays
there.

`e_periods`: `k = 5` from time `0`, `k = 7` from time `10`.
Initial assignments are evaluated with `k = 5`, so `q = 10` and `A = 5`
throughout, also after time `10`. `B(t) = 10 * (1 - exp(-t))`.

Re-evaluating the initial assignments in later periods would give `q = 10`
and `A = 5` in the simulation period of `e_preeq`, and `q = 14`, `A = 7` after
time `10` in `e_periods`.
Ignoring the condition table for initial assignments would give `q = 2` and
`A = 1`.

`e_override`: `q = 7` and `k = 5` from time `0`, `k = 7` from time `10`.
The condition value replaces the initial assignment of `q`, so `q = 7`
throughout. The initial assignment of `A` is evaluated with `k = 5`, so
`A = 5` throughout. `B(t) = 7 * (1 - exp(-t))`.
Applying the condition value and then evaluating the initial assignment would
give `q = 10`.
""")

# problem --------------------------------------------------------------------

sbml_file = Path(__file__).parent / "model.xml"

k_model = 1
k_preeq = 3
k_main = 5
k_late = 7
q_override = 7

ant_model = f"""
model petab_test_0045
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

problem = Problem()

problem.add_condition("c_preeq", k=k_preeq)
problem.add_condition("c_main", k=k_main)
problem.add_condition("c_late", k=k_late)
problem.add_condition("c_override", q=q_override, k=k_main)

problem.add_experiment("e_preeq", "-inf", "c_preeq", 0, "c_main")
problem.add_experiment("e_periods", 0, "c_main", 10, "c_late")
problem.add_experiment("e_override", 0, "c_override", 10, "c_late")

problem.add_observable("obs_q", "q", noise_formula="1")
problem.add_observable("obs_a", "A", noise_formula="1")
problem.add_observable("obs_b", "B", noise_formula="1")

ts = {
    "e_preeq": [0, 10],
    "e_periods": [0, 5, 15],
    "e_override": [0, 5, 15],
}
for experiment_id, times in ts.items():
    for obs_id in ("obs_q", "obs_a", "obs_b"):
        for t in times:
            problem.add_measurement(
                obs_id, experiment_id=experiment_id, time=t, measurement=1
            )

problem.add_parameter("kB", lb=0, ub=10, nominal_value=1, estimate=True)

# solutions ------------------------------------------------------------------


def expected(experiment_id: str, obs_id: str, t: float) -> float:
    if experiment_id == "e_preeq":
        q = 2 * k_preeq
        return {"obs_q": q, "obs_a": k_preeq, "obs_b": q}[obs_id]
    q = q_override if experiment_id == "e_override" else 2 * k_main
    return {
        "obs_q": q,
        "obs_a": k_main,
        "obs_b": q * (1 - exp(-t)),
    }[obs_id]


simulation_df = problem.measurement_df.copy(deep=True).rename(
    columns={MEASUREMENT: SIMULATION}
)
simulation_df[SIMULATION] = [
    expected(row[EXPERIMENT_ID], row[OBSERVABLE_ID], row[TIME])
    for _, row in simulation_df.iterrows()
]

case = PetabV2TestCase.from_problem(
    id=45,
    brief=(
        "Simulation. Initial assignments to a parameter and a species "
        "are evaluated once, after the first period's condition changes. "
        "Condition changes replace initial assignments."
    ),
    description=DESCRIPTION,
    model=sbml_file,
    problem=problem,
    simulation_df=simulation_df,
)
