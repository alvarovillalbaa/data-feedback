# Temporal split successor

Status: `ai03-temporal-split/1.0.0` recorded and replayed, 2026-11-16.

Use the [v1.1 exposure checks](../successors/temporal-split-v1.1/README.md) for
new splits and releases. Changed exposure behavior lives in v1.1. This page
describes the archived study.

The original `pipeline.split()` resolves a preassigned split before checking
`test_after`. On the existing fixture, all 50 records have event time
`2026-01-01T00:00:00Z` and a prior `train` assignment. A cutoff of
`2025-01-01T00:00:00Z` leaves all 50 in training; the original retrieval audit
accepts them. This contradicts the API's whole-group time holdout requirement.

The isolated successor refuses conflicting prior nonholdout assignments
and known exposures rather than relabeling used material into an apparently
fresh test. Existing test/development holdouts stay protected. A recent member
holds out its complete parent/family/entity/session/exact/estimated-near group,
including records removed by curation. An independent cutoff check at exposure,
review-feedback and release boundaries rejects stale original states.

Aware instants are normalized to UTC. Explicit offset field ranges and exact
fractional precision checks prevent overflowing offsets and truncation across
the cutoff. No-cutoff calls retain the original behavior. Source/state ledgers
remain caller-protected local JSON, not authenticated records of unknown uses.

Original source, protocols, frozen studies and outcomes remain unchanged. Only
authored synthetic fixtures and in-memory derived test cases are used. There is
no new corpus, training, provider, environment, export copy or publication.

The cutoff means **holdout-only**, not mandatory relabeling into `test`.
Existing `test` and `development` namespaces remain intact; fresh unassigned
recent groups receive `test`. A prior `train`/`feedback` assignment or explicitly
known exposure of any member refuses the entire operation. It never drops the
conflicting member or creates a cleaner subset. Removing old assignments in a
synthetic counterfactual demonstrates routing only, and does not establish a
fresh or untouched empirical holdout.

`instant()` accepts an aware calendar timestamp with `T`, seconds and `Z` or a
signed `HH:MM` offset, normalized to UTC. Offset hours must be 00–23 and minutes
00–59. Fractions may have up to six fractional digits; further digits
must all be zero. Nonzero precision that Python's microsecond parser would lose
is rejected, as are naive times, malformed offsets and invalid dates. These
checks apply to every record in a cutoff-enabled ledger, including unselected
members, and to the cutoff. No-cutoff calls delegate to the original owner.

Use the source-pinned successor module explicitly:

```python
import temporal_split_v1 as temporal

state = temporal.split(admitted_state, {
    "seed": 17, "near_threshold": 0.8,
    "test_after": "2026-01-01T00:00:00Z",
})
state = temporal.record_exposure(state, {"retrieval": authorized_record_ids})
```

`split`, `audit`, `record_exposure`, `review_export`, `apply_feedback`, `release`
and `check_release` preserve their owner interfaces, except for the explicit new
exposure helper and optional known exposures on `split`. The temporal review
packet is for feedback; it refuses heldout selected records rather than silently
filtering them. A separate declared evaluation workflow is needed to annotate
heldout evaluations. Dataset release may include correctly protected holdout
records for evaluation; release does not grant permission to train on them.

`record_exposure()` returns a new ledger with explicit known-use IDs. `audit()`
is read-only and does not secretly record exposures. Callers must carry prior
known-use metadata forward or supply it at splitting. Unknown external uses,
manual removal of protected history and semantic contamination remain unproven.
The local JSON ledger and manifests must remain protected by the caller.
`TemporalBoundaryError.report` retains group IDs, all member IDs, recent members,
prior namespaces, known exposures and input/group hashes without copying content.
Other malformed timestamps fail explicitly before calling the owner operation.

Public eligibility/use boundaries validate the actual imported owner module
paths and bytes against [baseline.json](../successors/temporal-split-v1/baseline.json),
whose hash is fixed in the successor source. This also applies to no-cutoff
delegation. A changed owner, foreign import origin or altered binding manifest
requires a new scientific version; the diagnostic runner alone is not the guard.

All 22 declared diagnostic cases completed and replayed exactly: 15 expected
denials, seven accepted observations and zero unexpected failures. The original
50-record/10-group bypass is retained as an observed defect, not promoted to
successor eligibility. Eleven focused tests cover all six grouping edge types,
ancestor chains, unselected recent members, known-use refusal, protected
holdouts, before-delegation release refusal, source tampering, fractional/offset
boundaries and no-cutoff compatibility. All 25 original unit tests pass.
Read-only checks also validate all 56 retained dataset releases and two stored
artifact envelopes, including superseded pilot evidence, with identical
no-cutoff `check_release()` results. Those 56 releases are not 56 new or
independent experiments. The original nine frozen files and all bound pilot/main
ledger/analysis/provenance hashes remain exact.

Canonical evidence is the [protocol](../successors/temporal-split-v1/protocol.json),
[freeze](../successors/temporal-split-v1/freeze.json),
[results](../successors/temporal-split-v1/results.json),
[receipt](../successors/temporal-split-v1/receipt.json) and
[verification](../successors/temporal-split-v1/verification.json).
The implementation, tests, baseline and runner stay outside original freeze
discovery. To verify without installation or overwriting results:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:../research-contracts/src:successors/temporal-split-v1/src python3.12 -m unittest discover -s successors/temporal-split-v1/tests
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:../research-contracts/src python3.12 successors/temporal-split-v1/scripts/diagnostics.py check-bindings
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:../research-contracts/src python3.12 successors/temporal-split-v1/scripts/diagnostics.py replay
```

This turn reused the existing compatible FND validator read-only. The source
export/full original study replay remains pending: both create temporary copies,
and Storage Guard's current-turn export preflight refused 4.1 GiB free against
the 30.0 GiB reserve. No copy or installation bypassed that refusal. Historical
source-export receipts retain their historical scope. The next action is a
guarded bounded successor export replay once reserve is available, then a
separately designed real-corpus study if authorized. No new downstream effect,
training benefit, human savings or permission/sensitivity proof is claimed.
