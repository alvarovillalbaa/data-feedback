# Synthetic multiplier worlds v1

Last updated: 2026-10-31

Purpose: test lineage, duplicate handling, filtering harm and correction effects
in a fixed retrieval reader. Composition: eight pilot worlds and forty main
worlds, each with ten rule families (eight common, two rare), duplicated source
documents and twenty held-out queries. An earlier eight-world pilot is retained
as superseded evidence. Do not combine its rows as independent observations.

Collection: seeded local generator `experiments/study.py`, exact source hashes,
acquisition timestamp/method and permissions in every source manifest. No scraped,
customer, employee, candidate, vehicle or site data is present. All entities and
rules are invented. Sources grant research and redistribution permission for
the synthetic fixtures authored here. That statement grants no rights over the
cited publications or future input datasets.

Preprocessing: admission and sensitivity review, duplicate/family union, grouped
splits, deterministic curation, release validation. Every release directory has
FND-01 dataset.json and records.json with provenance/history. Rejected IDs and
reasons, fixed random audits and review frames remain in the world directory.
Labels are rule-generated oracle references; no human annotation occurred.

Splits: every source document is training-only; query source/entity IDs are
disjoint and never enter the corpus. Abstract rule identity deliberately transfers
to held-out queries. Pilot/main world seeds are disjoint. Family grouping includes
exact and declared near matches, parent, entity and session edges. This synthetic
design is unsuitable for claims about contamination in pretrained models.

Limitations: arithmetic toy tasks, favorable source ordering for family selection,
quality/rarity confounding, oracle reviewers, simulated labor and no physical
validation. No training effects, real labor savings or privacy guarantee follow.
The quality filter failed the rare-case promotion gate. Use for software research
and reproducibility; no control, maintenance, safety or production decision use.

Retention/withdrawal: keep original scientific evidence. Logical withdrawal is
recorded in the current state registry; consumers must validate a historical
release against that registry. Old files cannot be silently overwritten. The
offline library cannot force deletion from independently held copies.
