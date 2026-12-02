# PEtab test case 0045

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
