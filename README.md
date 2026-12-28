# Military Family Welfare Intelligence & Optimization Platform

Research-oriented prototype for the analysis, simulation, and optimization of administrative welfare services and limited institutional resources.

## Research documentation

- [Research papers and reading order](research-papers/README.md)
- [Computational architecture and technical sources](docs/architecture.md)
- [Experiment design and eight-week roadmap](docs/experiments.md)

This repository is scoped to administrative welfare services, not clinical triage or military operations. The proposed research is experimental, using synthetic or properly authorized de-identified data. No claims of deployed functionality, institutional validation, or completed research are made at this stage.

## Implemented experimental core

- [Implementation and reproducibility](docs/implementation.md)
- [Public datasets and acquisition](data/README.md)
- [Research benchmark results](results/)
- [Experimental findings and limitations](docs/findings.md)
- [Sequential allocation and dynamic policies](docs/online-allocation.md)
- [Focused literature track](research-papers/robust-equitable-allocation.md)

Run `python -m pip install -r requirements.txt`, then `python -m unittest discover -s tests -v` and `python -m welfare.benchmark --quick --seeds 2`. Use `python -m welfare.acquire --source all` for public aggregate panels. No web interface required.

Results are experimental; read acquisition provenance and solver statuses before interpreting them.
