# Training views v1

The producer reads an [authored source manifest](../../fixtures/training/manifest.json)
and its [task records](../../fixtures/training/tasks.json). Keep these and the
evaluation environment separate from every generation or training process.
The example contains six invented cases. Its visible development and test
records exercise routing only. No human labels or blind evaluation are implied.

## Prepare and verify

With Python 3.11 or later and the declared FND-01 dependency available, choose
a new output directory. Set `PYTHONPATH=src` for source execution.

```sh
python3 -B -m data_feedback.training materialize fixtures/training/manifest.json views --seed 42 --revision fixture-v1
python3 -B -m data_feedback.training verify views --sha256 "$RECEIPT_SHA256"
```

Retain the first command's `receipt_sha256` independently in
`RECEIPT_SHA256`. Both commands return a JSON object with `receipt` and
`receipt_sha256`. The latter hashes canonical `receipt.json` bytes. The
Python equivalents are `materialize(manifest, root=..., directory=...,
seed=..., revision=...)` and `verify_receipt(directory, expected_sha256=...)`.
Each returns the receipt alone. Only pass verified evidence to a controller.

## Admission

1. The source must have confirmed rights, redistribution approval, a synthetic
   classification, review and lineage. Training requires both `train` and
   `verify`, development and test require `evaluate`, feedback requires
   `feedback`. A quarantine or unsupported row policy blocks the batch.
2. Before deduplication, use AI-03 grouping on family, entity, session,
   parent and model-visible input. The comparison text uses NFKC, casefold
   and collapsed whitespace. Estimated similarity uses token-set Jaccard.
   Changing an answer cannot hide duplicated input. A conflict with an
   existing assignment or a known exposure of a protected record fails.
   Register all versions and related templates under common family IDs.
3. Curate exact duplicates once. Conflicting supervision blocks export.
   Only accepted training rows reach the three JSONL files. The example
   produces one assistant demonstration, one distinct chosen/rejected pair
   and one prompt with a versioned external verifier reference. Verifiable
   rows exclude answer keys. Their actual verifier belongs to the caller.
   Ordering by hash of seed and record ID gives nested prefixes.
4. The FND-01 artifact envelope binds the receipt. The receipt binds the
   manifest hash, split counts and digests, exact views, exclusions and
   train-only lineage. A timestamp belongs to the envelope. Replay can
   produce identical receipts at different times.

## Withdraw a source

Supply the complete protected registry, with paths relative to its file and
adapters in parent-first order. In this example replace `PIN` with the
independently retained receipt digest.

```json
{
  "receipts": {"PIN": "views"},
  "adapters": [
    {"adapter_id": "draft", "receipt_sha256": "PIN", "view": "sft", "parents": []},
    {"adapter_id": "refined", "receipt_sha256": "PIN", "view": "pairs", "parents": ["draft"]}
  ]
}
```

`python3 -B -m data_feedback.training impact registry.json synthetic-v1`
rechecks the exported views and reports affected rows, direct adapters and
descendants. The registry remains useful when the original source disappears.
Apply the result in the current release registry and retire the affected
adapters before reuse. This calculation cannot remove files or update a
deployed system. It conservatively counts the entire registered view even
if training consumed a subset.

## Limits

Trusted local paths, protected source manifests and accurate declarations
are prerequisites. Hashes neither grant permission nor guarantee privacy.
Keep the source mapping and current withdrawal decisions with the producer.
The handoff does not discover unknown historical exposure, prove semantic
disjointness, provide process isolation or validate model quality. It is
additive to the [original API](api.md). Reproduce the frozen original
study from its archived revision. Its computational input list predates
this module.
