# Restricted-data reproduction recipe

Last updated: 2026-10-31

Reproduce the public workflow with the sanitized synthetic fixtures first.
Keep restricted raw sources inside their authorized storage and retention
policy. A source manifest can point to a confined local locator with a raw-byte
hash, immutable version, acquisition evidence, allowed uses and access basis;
it is not authorization to redistribute the bytes. Hashes can expose sensitive
content through guessing and must receive the source's own handling policy.

Record the source owner's license/permission reference, intended research use,
redistribution restrictions, sensitivity review, retention/deletion duties and
qualified reviewers before admitting real data. Missing decisions quarantine
records. Seeded detectors are diagnostic signals only; inspect likely sensitive
fields through an authorized review process. Do not upload restricted content
to models or other stores as a workaround.

Generate family/entity/session groups before paraphrasing or feedback. Freeze
development/final tests, prompts, retrieval stores and judge demonstrations
under separate namespaces. Retiring a final-test case requires a new dataset
version and explicit transition; v1 refuses direct feedback on held-out rows.

The current release gate deliberately permits synthetic-only sources. Extending
it to real restricted data needs a reviewed policy and new version; do not edit
the sensitivity label to pass the gate. Reproduction by an authorized receiver
should resolve the same source hashes locally and export only approved derived
summaries. Maintain the withdrawal registry and rebuild affected descendants;
report unavailable source access rather than simulating successful receipt.
