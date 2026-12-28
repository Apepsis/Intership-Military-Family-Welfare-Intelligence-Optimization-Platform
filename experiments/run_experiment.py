"""YAML-driven experiment runner.

    python -m experiments.run_experiment configs/experiments/<name>.yaml

Each config names a dataset (see experiments/datasets.py: synthetic, madrid,
nyc, or peru_db) and an experiment type: baseline_comparison (runs
welfare.fairness.compare_fairness_strategies), sensitivity (sweeps a named
parameter through welfare.optimization.multiobjective.epsilon_constraint_frontier),
ablation (welfare.evaluation.ablation.run_ablation over welfare.model.solve),
stress (welfare.evaluation.stress.run_stress_battery), or bootstrap
(welfare.evaluation.bootstrap's block vs i.i.d. CIs on a chosen series).
The config's `seed` is threaded into both dataset generation (where
applicable) and every stochastic step, so a rerun of the same config
reproduces the same result (checked in tests). Results are written as JSON
to `output` (default: results/experiments/<name>.json) with a `config` key
echoing the exact config used, for provenance.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import yaml

from welfare.model import solve
from welfare.fairness import compare_fairness_strategies
from welfare.optimization.multiobjective import epsilon_constraint_frontier
from welfare.evaluation.ablation import run_ablation
from welfare.evaluation.stress import run_stress_battery
from welfare.evaluation.bootstrap import block_bootstrap_ci, iid_bootstrap_ci

from .datasets import load_dataset


def _budget_from_fraction(d, fraction):
    return int(fraction * d.mean(axis=0).sum())


def run_baseline_comparison(d, budget, params):
    return compare_fairness_strategies(d, budget, tau=params.get("tau", 0.5))


def run_sensitivity(d, budget, params):
    return epsilon_constraint_frontier(d, budget, epsilons=params.get("epsilons", [0.0, 0.2, 0.4, 0.6, 0.8]))


def run_ablation_experiment(d, budget, params):
    baseline_kwargs = dict(d=d, budget=budget, **params.get("baseline", dict(tau=0.5, mode="expected", objective="mean")))
    variants = params.get("variants", {"no_fairness_constraint": dict(tau=0.0, mode="none")})

    def metric(result):
        return result.objective

    result = run_ablation(solve, baseline_kwargs, variants, metric)
    for record in [result["baseline"]] + list(result["variants"].values()):
        record["kwargs"] = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in record["kwargs"].items()}
    return result


def run_stress(d, budget, params):
    return run_stress_battery(solve, d, budget, extra_kwargs=params.get("extra_kwargs", dict(objective="mean")))


def run_bootstrap(d, budget, params):
    group = params.get("group", 0)
    series = d[:, group].astype(float)
    return dict(group=group, n=len(series),
                iid=iid_bootstrap_ci(series, n_boot=params.get("n_boot", 2000), seed=params.get("seed", 0)),
                block=block_bootstrap_ci(series, n_boot=params.get("n_boot", 2000), seed=params.get("seed", 0)))


EXPERIMENT_TYPES = dict(baseline_comparison=run_baseline_comparison, sensitivity=run_sensitivity,
                         ablation=run_ablation_experiment, stress=run_stress, bootstrap=run_bootstrap)


def _default(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return str(o)


def run_config(config):
    name = config["name"]
    seed = config.get("seed", 0)
    np.random.seed(seed)
    dataset_cfg = config["dataset"]
    d = load_dataset(dataset_cfg["source"], {**dataset_cfg.get("params", {}), "seed": seed})
    exp_cfg = config["experiment"]
    exp_type = exp_cfg["type"]
    if exp_type not in EXPERIMENT_TYPES:
        raise ValueError(f"unknown experiment type: {exp_type}; choose from {list(EXPERIMENT_TYPES)}")
    budget = exp_cfg.get("budget") or _budget_from_fraction(d, exp_cfg.get("budget_fraction", 0.7))
    result = EXPERIMENT_TYPES[exp_type](d, budget, exp_cfg.get("params", {}))
    return dict(name=name, seed=seed, dataset=dataset_cfg, experiment_type=exp_type,
                budget=budget, dataset_shape=list(d.shape), result=result, config=config)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("config", type=Path)
    p.add_argument("--out", type=Path, default=None)
    args = p.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    output = run_config(config)
    out_path = args.out or Path(config.get("output", f"results/experiments/{config['name']}.json"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(output, indent=2, default=_default) + "\n", encoding="utf-8")
    print(out_path)


if __name__ == "__main__":
    main()
