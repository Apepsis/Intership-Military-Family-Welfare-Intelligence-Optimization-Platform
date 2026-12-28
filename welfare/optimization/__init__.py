"""Mathematical optimization engine.

welfare.model (the repository's original module) already implements the
deterministic core: exact greedy and independent MILP allocation under mean,
worst-case and CVaR objectives, with expected- and scenario-robust-fairness
quotas. This package extends it:

  stochastic      Sample Average Approximation (explicit framing of
                   welfare.model.solve's mean objective as SAA), Monte Carlo
                   out-of-sample evaluation, and chance-constrained allocation.
  robust          Budgeted ("Gamma") uncertainty sets (Bertsimas-Sim) as a
                   continuous-uncertainty alternative to the existing
                   finite-scenario worst-case mode.
  dro             A Wasserstein distributionally robust fairness quota, with a
                   closed-form correction derived from Kantorovich duality.
  multiobjective  Weighted-sum and epsilon-constraint scalarizations, explicit
                   Pareto-frontier construction and sensitivity analysis, for
                   coverage / unmet-demand / regional-disparity trade-offs.

Every solver call records status, objective, solve time and (for MILP) the gap,
exactly like welfare.model.Solution -- an infeasible or non-optimal result is a
reported outcome, never silently hidden.
"""
