"""Discrete-event queueing simulation (SimPy).

Every model here is a SIMULATED administrative process -- a generic queueing
abstraction (arrivals, service, waiting) parametrized by hypothetical rates
chosen for the experiment -- not a reproduction of any real Peruvian military
welfare office's actual case-processing system, which this project has no
operational access to. `administrative_pipeline`'s five stage names
(reception, validation, assignment, service, resolution) are the same five
stages welfare.database's `administrative_workflows` table uses for the
synthetic case data (see welfare/synthetic.py), chosen because they are a
generic, widely applicable administrative-process pattern, not because any
confirmed document describes a specific office's workflow in these exact
terms (see PERUVIAN_INSTITUTIONAL_CONTEXT.md).

queueing.py provides:
  mm1                  Single-server M/M/1 queue.
  mmc                  Multi-server M/M/c queue (Erlang-C cross-checked).
  general_service      M/G/c: exponential arrivals, an arbitrary service-time
                        sampler (cross-checked against the Pollaczek-Khinchine
                        formula for the c=1 case).
  variable_arrival     Non-homogeneous Poisson arrivals (thinning method) into
                        an M(t)/M/c queue -- no closed-form comparison exists;
                        used to show time-of-day-style demand peaks moving the
                        bottleneck.
  administrative_pipeline
                        A 5-stage tandem queueing network (one M/M/c-style
                        station per stage), reporting per-stage and
                        end-to-end waiting time, queue length, throughput,
                        utilization and backlog, and naming the
                        highest-utilization stage as the bottleneck.

Every simulation reports simulated steady-state statistics alongside the
exact theoretical M/M/1 or M/M/c (Erlang-C) prediction where one exists, so
correctness can be checked directly rather than assumed.
"""
