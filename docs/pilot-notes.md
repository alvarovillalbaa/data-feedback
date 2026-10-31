# Pilot and deviations

Last updated: 2026-10-31

Eight exploratory worlds (101–108) exercised all 21 policies before main worlds
were opened. Original results remain in results/pilot-initial at source revision
ea2ee87. Family-quality achieved .7125 query accuracy versus .1125 for its
size-matched random control, paired difference .60. Rare accuracy was zero
versus .125, so the proposed rare-case promotion floor failed.
Pilot paired standard deviation was .16036. The normal paired approximation
((1.96+.84)*sd/.10)^2 gives 20.16 independent worlds. The planned 40 main worlds
are retained to increase precision; neither that approximation nor a synthetic
bootstrap proves power under real corpus shift. No optional stopping is allowed.

Before freeze, a new invariant test showed that correcting a parent must also
invalidate existing descendants and their exports. The importer now records
invalidated derived rows, removes them from selection, and revokes old exports.
The original benchmark did not export feedback-corrected states; source correctness
and downstream predictions were unaffected, but ledger format changed. A second
pilot is retained under results/pilot using the corrected implementation.

A reporting fix retains both planned secondary comparisons for mixed structured
feedback; the original summary overwrote the earlier comparator in one field.
All original query rows are retained. No final outcomes informed these changes.
The sample size, primary contrast and rare-case floor stay fixed. Review seconds
and total effort remain explicitly simulated. Different selection policies share
a maximum budget, not an equal realized sample count; exact matched selections
and effort apply only to the structured/preference pair.
