"""Experimental-methodology utilities: bootstrap confidence intervals (i.i.d.
and block, the latter for temporally dependent series), empirical
computational-complexity profiling, and a generic ablation-comparison
harness. These are generic statistical/engineering tools, not tied to any
one welfare.* model -- they take a callable or a series and work on its
output, so the same code supports forecasting residuals, optimization
objectives, queueing waits, or anything else in this project.
"""
