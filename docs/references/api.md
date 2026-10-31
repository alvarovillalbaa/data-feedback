# Offline API and trust boundaries

Last updated: 2026-10-31

All functions return new JSON values; caller inputs remain unchanged. State is
an auditable local ledger, not an authenticated database. Callers must protect
state and source manifests from unauthorized changes. Never deserialize code.
FND-01 validates interchange only; admission decisions remain the producer's duty.

`ingest(manifest, root=..., revision=...)` reads only confined relative JSON
source paths and verifies raw-byte SHA-256. Each source declares immutable
version, URL/URN, acquisition method/time, permission basis, license reference,
allowed uses, redistribution, sensitivity and retention. Each record has stable
identity, content, modality, family/entity/session, parent IDs, timestamp,
sensitivity review, quality and uncertainty. Missing rights/provenance or
unresolved sensitivity quarantine the record. Bad raw hashes, ambiguous JSON,
unresolved parents and cycles stop admission. Source raw bytes remain outside
exports; quarantine retains identifiers, content hashes and reasons only.

`split(state, policy)` unions parent, family, entity, session, exact-byte-content
and token-Jaccard near matches **before selection or feedback**. The threshold
is explicit, estimated near duplicates are labeled, and original groups remain
available even when selection rejects members. Time cutoff holds out the whole
group if any member is recent. Conflicting preassigned splits fail. Namespaces
are train, development, test and feedback. `audit(state, exposures)` checks known
IDs in prompt, retrieval, judge-demonstrations and feedback namespaces; arbitrary
unregistered external text and semantic contamination remain unproven.

`curate(policy, state)` applies a quality floor, exact/family selection and an
optional record budget with seeded random or stratum-round-robin selection.
Family selection retains the first stable record ID, not a truth oracle.
Rejection reasons, counts, config, seed, source revision and output digest remain
in history. The implemented order is admission/parsing/validation/sensitivity,
duplicate grouping, quality selection, split audit and release. Sensitivity
signals precede grouping to avoid retaining quarantined content in exports.

`review_export(policy, state)` retains the full sampling frame, selection reasons
and exact first-order inclusion probabilities. Independent Bernoulli sampling
supports random, uncertainty-weighted, diversity-weighted and mixed selection.
Counts vary; policies do not imply equal realized annotation cost. Random audits
must use a separate fixed stream, including rejected source rows. Packets contain
blank labels, reviewer type and reason fields; study-generated references remain
separate. A human packet must be reviewed within the source's authorized storage.

`apply_feedback(version, state)` preserves human/model-generated/rule-generated/
adjudicated label sources and requires rubric, reviewer, confidence, reason,
timestamp, resolved status and measured/simulated effort. Corrections produce
new records with inherited lineage and splits, and supersede the old record.
Test/development records cannot become tuning data. A future experiment must
explicitly retire those tests and create a new manifest; v1 has no automatic
recycling path. Unresolved disagreements cannot produce corrections.

`release(version, state, directory=..., source_root=..., created_at=...)` verifies
source bytes again and emits `records.json` and an FND-01 `dataset.json`, using
the intersection of source allowed uses. **v1 exports synthetic-only sources**;
real restricted-data export needs a separately reviewed admission policy.
Versions and output directories cannot be overwritten. `check_release` checks
payload integrity and the current ledger for revoked/superseded dependencies.

`withdraw(ids, state)` follows all descendants and locates every affected export
through transitive record dependencies. The new ledger marks affected exports
revoked and removes affected records from selection. Historic bytes are preserved
as research evidence; consumers must consult the current ledger. Physical erasure
from third-party copies is outside this offline tool. A changed source permission
requires withdrawing all records from that source before any subsequent export.

CLI `run` emits FND-01 artifacts for state, review and diagnostics as well as the
dataset. `feedback STATE INPUT NEW_STATE`, `withdraw STATE INPUT NEW_STATE` and
`check STATE RELEASE/dataset.json` support subsequent ledger operations. Internal
library states are payloads; `data_feedback.releases.envelope` can wrap each
stage payload for interchange. No live network, provider or executable template
is supported.
