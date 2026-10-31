# AI-03 release audit

Last updated: 2026-10-31

The AI-03 offline software and bounded synthetic research release are complete.
The quality policy **fails promotion** because it removes rare cases. Real
corpus studies, human review, training and product deployment are separate
extensions; no evidence from this synthetic task is promoted to those claims.
Only AI-03 is implemented here. AI-02 remains independently pending annotation.

| Requirement | Inspected evidence | Result |
|---|---|---|
| R01 immutable source | pipeline.ingest; per-world manifest/raw hashes; release rechecks bytes | Every accepted/exported record resolves |
| R02 allowed use | source permission, license reference, intersection in release; missing-rights fixture | Explicit decisions; unknown rights quarantine |
| R03 family identity | union groups across source/entity/session/parent/exact/near; split/exposure tests | No known leakage; semantic absence unproven |
| R04 transforms | history with config/seed/revision/counts/reasons/hash; byte-exact replay | Reproducible within declared source universe |
| R05 label source | typed feedback metadata, rule-generated study labels | Human/model/adjudicated sources remain distinct |
| R06 corrections/withdrawal | immutable corrected child, invalidated descendants, transitive export dependencies; four lifecycle tests | Stale exports rejected and revoked |
| R07 selection bias | full frames, known Bernoulli probabilities/reasons, independent random audit | Selected averages never stand for corpus quality |
| R08 quarantine | missing permission/sensitivity/provenance paths; detector fixtures | Fail closed; no detection-based privacy claim |
| T01–T02 / M1 | source/record fixtures in tests/unit and fixtures/; accepted/quarantined/corrected/withdrawn lifecycle assertions | Executable examples with expected histories |
| T03–T05 / M2 | deterministic curation, grouping, feedback importer, FND-01 release/CLI | Usable offline implementation |
| T06–T07 / M3 | eight-world corrected pilot, original pilot retained, sample-size rationale, protocols/study.json + freeze.json | Frozen before final study |
| T08–T09 / M4 | 21 arms × 40 worlds; 16,800 final rows; paired bootstrap; audit packets and downstream reader results | Complete bounded comparison; adverse effects retained |
| T10–T11 / M5 | installable project metadata, library/CLI, standalone examples, gitless source proof, dataset card and restricted-data recipe | Source release usable with FND-01; fresh install unproven |
| G01 provenance | all released records have source manifest, raw hash, permission and history | Pass for synthetic universe |
| G02 split integrity | group/conflict/namespace assertions and all world dataset checks | Pass for registered data |
| G03 stale releases | correction parent/descendant tests, withdrawal impact and check_release | Pass; third-party physical erasure outside tool |
| G04 audit/effort | fixed random frames and HT residual estimates per policy; measured/simulated effort tags | Pass; all study labor is simulated |
| G05 conclusion | report, full ledgers, primary interval and rare floor | Research conclusion reproduced; promotion fails |

[source-export-final.json](source-export-final.json) proves 25 T2 unit tests,
3,360 corrected-pilot and 16,800 final query rows reproduced exactly, 62 FND-01
dataset/artifact envelopes checked (including CLI), and a standalone CLI run.
Source and FND-01 were exported without Git histories; imports resolved to the
exports, networking was denied with a Python audit hook, and temporary export,
replay and CLI directories were removed. Original pilot contracts were checked;
its rows are superseded and not treated as additional independent samples.

The first isolated-check harness replaced socket.socket too early and prevented
the standard SSL module from importing. Its FAIL receipt is preserved; a socket
audit hook corrected the harness, without changing frozen study code/outcomes.
The second check passed. No failure was hidden or reported as scientific success.

Storage Guard measured 25.3 GiB free against 30.1 GiB required. No dependencies,
large worktrees, builds or databases were installed. Existing Python 3.12.14 and
validator packages were used read-only. The source archives and bounded receipts
do not prove fresh installation. No hosted CI, provider, real-corpus, real human
audit, physical, training or production result is claimed.

Fixture source/event timestamps are fixed synthetic metadata for deterministic
replay. Actual execution is ordered by local Git commits and elapsed runtime in
the provenance receipts; an exact wall-clock start/end was not captured. Local
freeze chronology is preserved; remote publication occurred after computation
and is not represented as an earlier public preregistration.

Publication and source-to-remote tree mapping are in [publication.md](publication.md)
and publication-map.json. Current head checks include git diff --check. The next
scientific step is a separately frozen, rights-cleared corpus study with a real
review budget; the present harmful filter must not be promoted automatically.
