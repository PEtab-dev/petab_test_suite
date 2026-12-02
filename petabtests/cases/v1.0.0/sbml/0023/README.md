# PEtab test case 0023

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
