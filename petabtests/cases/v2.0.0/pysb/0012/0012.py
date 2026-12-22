from inspect import cleandoc

from petab.v2 import Problem
from petab.v2.C import *

from petabtests._create import DEFAULT_PYSB_FILE, PetabV2TestCase, analytical_a

DESCRIPTION = cleandoc("""
## Objective

This case tests initial compartment sizes in the condition table.

## Model

A simple conversion reaction `A <=> B` in a single compartment, following
mass action kinetics.
""")

# problem --------------------------------------------------------------------
problem = Problem()

problem.add_condition("c0", compartment=3)
problem.add_experiment("e0", 0, "c0")
problem.add_observable("obs_a", "A", noise_formula=0.5)

problem.add_measurement("obs_a", experiment_id="e0", time=0, measurement=0.7)
problem.add_measurement("obs_a", experiment_id="e0", time=10, measurement=0.1)
problem.add_parameter("k1", lb=0, ub=10, nominal_value=0.8, estimate=True)
problem.add_parameter("k2", lb=0, ub=10, nominal_value=0.6, estimate=True)

# solutions ------------------------------------------------------------------

simulation_df = problem.measurement_df.copy(deep=True).rename(
    columns={MEASUREMENT: SIMULATION}
)
# PySB species are amounts, which are not changed by the compartment size.
#  The model only has first-order reactions, so the dynamics do not depend on
#  the compartment size either. See case 0036 for volume-dependent dynamics.
simulation_df[SIMULATION] = [
    analytical_a(t, 1, 1, 0.8, 0.6) for t in simulation_df[TIME]
]

case = PetabV2TestCase(
    id=12,
    brief="Simulation. Initial compartment size in condition table.",
    description=DESCRIPTION,
    model=DEFAULT_PYSB_FILE,
    condition_dfs=[problem.condition_df],
    observable_dfs=[problem.observable_df],
    measurement_dfs=[problem.measurement_df],
    simulation_dfs=[simulation_df],
    parameter_df=problem.parameter_df,
    experiment_dfs=[problem.experiment_df],
)
