# AI-03 — Data curation and feedback

**Proposed repository:** `data-feedback`  
**Status:** proposed research and software specification; no corpus has been collected, released, or used for training.  
**Source intent:** “Data and feedback” in [eng-research](https://app.notion.com/p/402a1ee8bd068049accae3dcf68095ae).  
**Specification date:** 2026-10-28. Experiment sizes, targets, and policies below are proposed settings.

## 1. Objective and independently useful product

Build an auditable pipeline that transforms authorized raw data and review feedback into versioned, documented datasets while preserving **where each example came from, why it was included, what rights apply, and which research split may use it**. Its standalone product is a curation CLI/library with dataset manifests, duplicate reports, annotation exports, lineage graphs, and data-quality diagnostics. It can serve a research group independently of the model runtime or any domain simulator.

The scientific objective is to determine when specific curation and feedback policies improve useful outcomes under equal resource budgets. Do not equate a higher quality score with a better model, or a lower duplicate count with a universally better corpus. Preservation of rare cases, coverage, and calibration may conflict with aggressive filtering.

Datasheets for Datasets motivates recording dataset composition, collection, intended use, and limitations. Lee et al. investigated deduplication and memorization/train-test overlap in particular language-modeling settings; this supports testing deduplication here, not assuming their effect size transfers. [AI-S06](https://arxiv.org/abs/1803.09010), [AI-S07](https://aclanthology.org/2022.acl-long.577/).

## 2. Questions and falsifiable hypotheses

**RQ1:** Which curation operations improve outcomes, and which merely shrink data? **H1:** Family-aware deduplication plus source-quality filtering improves a preregistered held-out task metric over a random size-matched subset without unacceptable rare-case loss.

**RQ2:** How should limited annotation effort be allocated? **H2:** An uncertainty/diversity-aware review policy improves error discovery per reviewer hour over uniform random sampling, while a random audit estimates the errors the selection policy misses.

**RQ3:** Does feedback retain value across versions and domains? **H3:** Structured corrections with provenance and explicit reason codes transfer better to a held-out scenario family than preference-only labels at equal annotation effort.

Initial research covers text, structured observations, simulator traces, and feedback labels. It excludes indiscriminate web scraping, undocumented customer data reuse, production model training, and claims that automatic detection alone establishes privacy or permission compliance. A later training study is a separately resourced workstream with frozen model and training settings.

## 3. Data model and functional requirements

| ID | Requirement | Required observable result |
|---|---|---|
| AI-03-R01 | Track immutable source identity | Raw artifact hash, source/version, acquisition method/time, and transformation lineage resolve for every accepted record |
| AI-03-R02 | Record allowed uses | Dataset-specific license/permission reference and machine-readable use restrictions accompany the manifest |
| AI-03-R03 | Preserve family identity | Exact/near duplicate clusters, source family, entity/session, and generated descendants share a split group |
| AI-03-R04 | Make transformations reproducible | Each stage records code/config version, seed when applicable, retained/rejected counts, and reasons |
| AI-03-R05 | Distinguish label sources | Human, model-generated, rule-generated, and adjudicated labels remain distinguishable |
| AI-03-R06 | Support correction and withdrawal | Superseded examples and their affected downstream exports can be located and revoked or rebuilt |
| AI-03-R07 | Expose selection bias | Sampling probabilities and review-selection reasons are retained where a sampling policy is used |
| AI-03-R08 | Quarantine unresolved material | Missing rights, unresolved sensitive fields, or unknown provenance cannot silently enter a releasable dataset |

The proposed `DatasetRecord` fields are `record_id`, `source_artifact_ref`, `source_family_id`, `parent_record_ids`, `content_hash`, `modality`, `event_time`, `license_ref`, `allowed_uses`, `sensitivity_tags`, `split_group_id`, and transformation history. `FeedbackRecord` carries target record/output, rubric version, label, confidence/uncertainty, reviewer type, reviewer pseudonymous ID, reason code, timestamps, and adjudication status.

Proposed interfaces are `ingest(source_manifest)`, `curate(policy, input_version)`, `split(grouping_policy)`, `review_export(selection_policy)`, `apply_feedback(feedback_version)`, and `release(dataset_version)`. Each produces FND-01 dataset/artifact manifests. Original restricted content is retained only within its authorized storage and retention policy; provenance can point to restricted sources without redistributing them. Hashes do not by themselves anonymize sensitive content.

## 4. Pipeline and split policy

The minimum pipeline is source admission → parsing → format validation → duplicate/family detection → sensitivity review → quality/coverage annotation → grouped split assignment → release validation. The implementation records stage order because some operations change what later stages detect. A quality filter must preserve its rejection log and a sampled audit set, allowing harmful exclusions to be discovered.

Create split groups before generating augmentation or model feedback. All children inherit their source family's split unless a documented task design requires another grouping and its leakage risk is reviewed. Hold out by entity/site/vehicle/session and time where transfer depends on those factors; random rows are inadequate for correlated time series. Validate that validation/test material is absent from prompts, retrieval answer stores, judge demonstrations, and feedback used to improve the tested system.

Use separate namespaces for training/tuning data, development evaluations, final tests, and operational feedback. A bad test outcome can become a future-version training example only after retiring it from the future final test set and recording the version transition. Never silently recycle the same example for training and reported held-out performance.

Sensitive-data detectors are imperfect. Use seeded synthetic canaries to measure detector behavior, targeted human review for likely sensitive fields, restricted access, and a quarantine path. Export sanitized fixtures for reproducibility. A detected personal identifier is a review signal; an undetected identifier is not proof of absence.

## 5. Research datasets and comparators

The first experiment uses a bounded, rights-cleared corpus plus generated engineering problems with known lineage. A second track consumes simulated EN-03 dispatch/AE-04 coordination traces or AE-07 inspection annotations when those projects produce them. Domain projects retain ownership of physical ground truth and measurement uncertainty. This repository owns transformations, provenance, and split integrity.

Compare raw admitted data, exact deduplication, near-duplicate/family grouping, quality filtering, diversity-preserving selection, and structured feedback. Use a factorial or staged ablation rather than changing all operations at once. Include both **equal-record/token-budget** and **equal-total-effort** comparisons: removal changes training/retrieval size, while annotation and filtering themselves cost time and compute.

For a retrieval study, fix the retriever, reader, query set, and answer scoring. Vary only the curated corpus policy and measure coverage plus end-task effects. For an optional small-model adaptation study, freeze architecture, initialization, optimizer, training tokens, and checkpoints; compare multiple seeds and include a random size-matched control. Do not claim a training effect from retrieval-only evidence.

Feedback policies compare random review, uncertainty selection, diversity selection, and a mixed policy. Keep a fixed random audit stream across policies. Measure review effort with actual time or a clearly marked simulation; synthetic reviewer labels cannot establish real labor savings. Correctness and usefulness judgments require a versioned rubric and adjudication, not simple majority voting presented as truth.

## 6. Metrics and inference

Data-level measures include provenance completeness, unresolved permission rate, duplicate/family leakage, label disagreement, coverage by declared strata, retained rare-case recall, sensitive-data detector false negatives on seeded fixtures, and transformed-record reproducibility. Always state the denominator and distinguish exact detected duplicates from estimated near duplicates.

The scientific primary endpoint is a downstream held-out task metric selected before confirmatory evaluation. Report dataset-level measures as explanatory variables. For feedback efficiency, report useful verified corrections per reviewer hour and the quality change after applying those corrections; review yield alone can reward repeatedly finding easy mistakes without improving the system.

Use paired scenario/query results when comparing corpus variants. Resample at source family or independent entity level. For adaptive annotation selection, keep inclusion probabilities where feasible and use the random audit for unbiased residual-error estimates; selected-label averages cannot estimate whole-corpus quality. Report uncertainty for rare but consequential errors rather than treating zero observed failures as zero risk.

A proposed pilot is sufficient to characterize at least the principal source families and rare-case strata, with its exact size chosen from corpus diversity and review capacity. Final sample size follows the smallest useful downstream effect and estimated variance. Release gates require 100% manifest lineage for accepted records and zero known cross-split family leakage, but these are engineering integrity requirements, not claims that all semantic contamination can be detected.

## 7. Dependencies, reuse, and training boundary

Only FND-01 schemas are a mandatory portfolio dependency. The pipeline must operate offline on fixture data without AI-01, FND-02, or hosted models. Optional adapters use AI-02 to label evidence support, AI-04 to route review, and AI-05 to curate authorized memory histories. Such automatically generated labels retain their source and confidence; they never silently become human gold labels.

AI-01 consumes released benchmark manifests. EN-01/EN-02 consume normalized literature measurements with unit/provenance metadata. AE-05 consumes durability observations grouped by engine/mission family, AE-06 consumes validated scenario packs, and AE-07 consumes annotated inspection examples. Evaluator feedback returns as a new artifact version, keeping the package dependency graph acyclic.

Training execution does not belong inside the core curation pipeline. A training runner can consume a release manifest and report results through FND-01. Split out a dedicated training repository only when independently reusable orchestration, checkpointing, or optimization research is actually specified; a speculative empty repository adds coordination cost without a scientific deliverable.

## 8. Backlog, milestones, and acceptance

| Stage | Concrete work | Exit evidence |
|---|---|---|
| M1 | AI-03-T01 define admission/rights metadata; AI-03-T02 build lineage and family fixtures | Accepted, quarantined, corrected, and withdrawn examples with expected histories |
| M2 | AI-03-T03 implement deterministic transforms; AI-03-T04 implement dedup/split audit; AI-03-T05 implement feedback import | Reproducible release manifests and deliberate leakage detection |
| M3 | AI-03-T06 create representative pilot; AI-03-T07 estimate annotation/sample budgets | Preregistered curation and feedback comparison |
| M4 | AI-03-T08 execute ablations; AI-03-T09 perform random quality audit and downstream evaluation | Data-level and downstream results, including negative effects |
| M5 | AI-03-T10 package offline tool; AI-03-T11 publish dataset cards and restricted-data reproduction recipe | Standalone usable release with no unexplained provenance gaps |

**AI-03-G01:** Every released record has resolvable provenance and an allowed-use decision. **AI-03-G02:** No known source family crosses forbidden splits. **AI-03-G03:** Correction/withdrawal fixtures identify all derived exports and prevent stale releases. **AI-03-G04:** Policy comparisons retain random audit evidence and distinguish measured reviewer time from simulation. **AI-03-G05:** Scientific completion accepts non-improvement or harmful-filter findings; promotion of a curation policy requires the preregistered downstream and rare-case criteria.

Proposed layout: `src/data_feedback/{admission,lineage,dedup,splits,feedback,releases}/`, `policies/`, `dataset_cards/`, `fixtures/`, `protocols/`, `tests/`, and `reports/`. Open decisions include initial corpus rights, retention policy, annotation expertise, rare-case definitions, and whether the first causal study concerns retrieval or training. None is resolved by the unlabeled source scores.
