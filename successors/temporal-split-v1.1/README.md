# Known holdout exposure checks

`ai03-temporal-split/1.1.0` audits supplied and recorded exposures against every
test or development assignment, including pre-cutoff records. A successful
split retains the supplied exposure record so later audits and releases can check
the same evidence. The checks cover recorded uses of synthetic data.

Use the v1.1 module for new temporal splits and release checks. The archived
v1 source, protocol and results remain replayable at their original hashes.
V1 can accept a pre-cutoff holdout when the caller provides its known exposure
to `split`. Earlier results retain that limitation.

```sh
PYTHONPATH=src:../research-contracts/src:successors/temporal-split-v1/src:successors/temporal-split-v1/tests:successors/temporal-split-v1.1/src python3.12 -m unittest discover -s successors/temporal-split-v1.1/tests
```
