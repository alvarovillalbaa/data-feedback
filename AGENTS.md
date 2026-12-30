# Working in data-feedback

Implement AI-03 only. Read README.md and docs/provenance/AI-03-data-feedback.md.
FND-01 owns portable envelopes. This repository owns admission, lineage, grouping,
correction and release eligibility; hashes do not grant rights or anonymize data.
Use synthetic fixtures only until source rights and sensitive-field review pass.
Never silently reuse final-test examples as feedback or training data.
Freeze computational inputs and protocol in Git before main outcome analysis.
Retain rejected records, failures, deviations and original study outcomes.
Run `PYTHONPATH=src:../research-contracts/src python3.12 -m unittest discover -s tests/unit`
and `git diff --check`. No providers, training, databases or dependency installs
are needed. Respect Storage Guard and preserve existing work.
