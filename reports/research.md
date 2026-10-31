# AI-03: synthetic curation and feedback study

Last updated: 2026-10-31

Family grouping plus a quality filter increased held-out arithmetic-query
accuracy by **49.5 percentage points** over a random size-matched corpus
(paired world bootstrap 95% interval **45.25–53.5 points**). It also removed
every rare rule. The combined accuracy-and-rare-case hypothesis failed its
preregistered promotion criterion. This is a completed bounded synthetic
comparison, not evidence for promoting the filter on real data.

## Question and scope

The supplied AI-03 spec asks when curation improves downstream usefulness and
when it merely shrinks a corpus, and how feedback selection affects correction
yield. The independent unit here is an invented world containing ten multiplier
rules, eight common and two rare. Each has source documents with deliberate
duplicates and errors, and separate held-out query documents/entities at two
new input values. Shared abstract rule identity is intentional; source family,
entity and row identity remain disjoint. Independent worlds, not 800 correlated
questions or 16,800 method/query rows, support the uncertainty statement.

All corpus documents were authored by the seeded generator and have explicit
research/redistribution permission. No public paper text, personal data,
licensed benchmark, hosted model or physical measurement was used. Rule quality
is a synthetic score deliberately correlated with common/rare status. Source
order makes family selection favorable; this is a stress distribution chosen
to expose tradeoffs, not a representative sample of engineering documents.

## Methods and freeze

The fixed reader extracts coefficients by an exact grammar, chooses the majority
coefficient per rule (lower coefficient on ties) and multiplies the held-out
input. The independent query reference uses repeated addition. The curation
intervention alone changes the reader's source store. Query truth is unavailable
to selection and quality scoring. A simulated reviewer can access the exact
source-rule reference to supply corrections; that oracle is not a deployable
reviewer. There is no training or claim of model adaptation.

Eight disjoint pilot worlds estimated paired standard deviation .16036, giving
20.16 worlds in the prospective normal approximation for a .10 accuracy effect.
Forty main worlds were retained for precision. The corrected pilot, protocol,
rubric and SHA-256 computational input map were committed at ff43a02 before main
outcomes. Main execution at 436e41d changed only publication tooling; the frozen
computational file hashes stayed identical. Original pilot artifacts, the
pre-freeze correction test and reporting deviation remain in
[pilot notes](../docs/pilot-notes.md).

The main study scheduled all 40 worlds, 21 arms/world, 20 queries/arm: **16,800
query rows**, with no failed/excluded worlds. Corrected pilot: 3,360 rows.
The original pilot's 3,360 superseded rows remain separately retained.
There are no purchased calls; elapsed runtime is in each provenance receipt.
Reviewer seconds are simulated at 30 seconds/selected record. Actual selected
counts and simulated costs remain visible. Curation effort comparisons share a
1,200-second simulated ceiling, include five seconds/inspected row and twenty
seconds/stored row, and report unused capacity. They do not equalize real labor.

## Outcomes

| Policy | Accuracy | Coverage | Rare accuracy | Mean records |
|---|---:|---:|---:|---:|
| Raw admitted | 0.0% | 100% | 0.0% | 44.4 |
| Exact dedup | 0.0% | 100% | 0.0% | 28.1 |
| Family selection | 81.0% | 100% | 82.5% | 10.0 |
| Family plus quality | 64.5% | 80% | 0.0% | 8.0 |
| Random, same eight-record budget | 15.0% | 59.75% | 20.0% | 8.0 |
| Random review, structured corrections | 69.5% | 100% | 71.25% | 44.4 |
| Mixed review, structured corrections | 46.5% | 100% | 67.5% | 44.4 |

All arms, including quality-only, diversity, their size-matched controls and
the equal-effort ceiling, are retained in results/main/analysis.json. Missing
answers count incorrect. Exact dedup alone does not overcome the intentionally
repeated erroneous paraphrases. Family selection works well conditional on
the chosen ordering; its result cannot establish a general deduplication effect.

Mixed structured feedback yielded 108.14 useful corrections per **simulated**
hour versus random's 99.14, while consuming 372.75 versus 603.75 simulated seconds
per world on average. It produced 23 points lower query accuracy than random
(paired descriptive interval −27.25 to −19.0 points). Higher discovery efficiency
therefore did not imply better downstream quality at these realized budgets.
This does not identify an equal-realized-cost H2 effect; selection counts differ.

Mixed structured versus preference-only feedback used identical selected rows,
labels and simulated effort; explicit corrections improved held-out query
accuracy by 46.5 points (descriptive interval 40.5–52.25). Preference-only labels
are retained without modifying the reader. This demonstrates the implemented
mechanism, not superiority to a learned preference-based system. Transfer is
limited to separate synthetic query families with shared rules; cross-domain
transfer remains untested. Only H1 was primary; secondary intervals are
descriptive, with no multiple-comparison discovery claim.

## Integrity, audit and limitations

Every accepted record resolves to a raw source hash, version, acquisition record,
permission and transformation history. Every exported record retains family,
entity/session, split group and labels. All known cross-split family leaks are
zero. The audit covers registered IDs and declared token similarity; it cannot
establish absence of semantic contamination outside the supplied universe.

Each world retains a separate fixed random audit stream (p=.25), the full
sampling frame, review inclusion probabilities/reasons, oracle labels and
Horvitz–Thompson residual error estimates after feedback. Rejection histories
remain available for auditing harmful filtering. Those estimates are design
based for the simulated record universe; an individual estimate can leave
[0,1] and is not clipped or mistaken for an exact population rate. Corrected
and preference arms share reference labels, so label disagreement is zero by
construction. This is no evidence of human agreement or adjudication quality.

Seeded sensitivity fixtures detect an email-shaped identifier and intentionally
miss an obfuscated identifier. Approval metadata remains required and v1 releases
synthetic sources only. Detector non-detection is never permission or proof of
privacy. The standalone corpus is sanitized and has no real individuals.

Independent arithmetic references, known-answer unit fixtures, deliberate leakage,
correction/withdrawal cases and gitless replay check the bounded outputs.
Human annotation, external replication, real corpora, real reviewer effort,
external-domain feedback transfer, hosted CI, fresh installation and product
readiness are not proven. A negative rare-case finding completes this synthetic
research comparison while blocking policy promotion. The wider AI-03 research
questions remain available for separately resourced empirical studies.

## Reproduction

Use README commands with research-contracts 0.1.0. `experiments/study.py replay`
compares all corrected-pilot and main rows, analyses and per-world artifacts
byte for byte, without Git or network access. It does not generate new samples.
`scripts/verify_release.py` exports bounded source archives, verifies datasets
and CLI in an isolated interpreter and removes its temporary resources.
See dataset_cards/synthetic-worlds.md and docs/references/restricted-data.md
before consuming or extending a release. Original results are immutable.
