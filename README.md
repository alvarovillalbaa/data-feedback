# Data and feedback

<!-- project-family:start -->
> **Project family:** [Engineering Research](https://github.com/alvarovillalbaa#engineering-research) · **Area:** AI
<!-- project-family:end -->

Last updated: 2026-11-16

AI-03 supplies an offline curation library and CLI: explicit source admission,
exact and estimated near duplicates, family-aware splits, review exports,
versioned corrections, withdrawal impact and FND-01 dataset releases.
Read [the supplied spec](docs/provenance/AI-03-data-feedback.md) and
[the API contract](docs/references/api.md). No service, provider or training
runner is required. Python 3.11+ and research-contracts 0.1.0 are required.

The [training view contract](docs/references/training-views.md) adds an offline
JSONL handoff for accepted demonstrations, preference pairs and verifiable
tasks. It also locates affected adapter descendants after a source withdrawal.

With research-contracts alongside this checkout, use:

```sh
export PYTHONPATH=src:../research-contracts/src
python3.12 -m data_feedback run fixtures/manifest.json /tmp/ai03-example --revision ai03-v1
python3.12 -m unittest discover -s tests/unit
python3.12 experiments/study.py replay
git diff --check
```

The output directory must be new. The example writes a complete state, duplicate
report, random annotation packet and dataset release. Quarantine records expose
identifiers, hashes and reasons only. Original restricted source bytes remain at
their authorized source, outside the export. The example is entirely invented.

The study compares fixed retrieval over curated synthetic engineering rules,
including random size controls, harmful filtering and simulated feedback. Its
results concern that bounded retrieval task. They cannot establish model-training
effects, real reviewer savings, sensitive-data absence or product readiness.
See [release evidence](docs/release.md) and [research report](reports/research.md).

Use the [known holdout exposure checks](successors/temporal-split-v1.1/README.md)
for new temporal splits and release checks. The archived
[temporal split successor](docs/temporal-split-v1.md) corrects the
prior-assignment bypass of a declared time cutoff. It preserves existing
test/development holdouts, refuses conflicting prior use, and rechecks complete
identity groups at exposure, feedback and release boundaries. The original
frozen source and study outcomes remain available unchanged.

[References](REFERENCES.md) · [Sources](SOURCES.md) · [Evidence limits](GAPS.md)
