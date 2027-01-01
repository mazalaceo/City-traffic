# Computing amendment before the first controlled simulation

ASSUMED resource bookkeeping, not a scientific comparison change. Reserve
2,100 seconds for all source analysis, failed attempts and the refined audit.
This deliberately exceeds their anticipated total. Count simulation setup,
route writing, collection and SUMO wall time against the remaining budget.
The 1,190-second process limit in PLAN.md is a maximum. If the final budget
has less time left, cap the process at that remaining time instead, retaining
30 seconds for collection. Reserve that WHOLE cap and collection allowance
on disk before starting; with less than 60 process seconds left,
start nothing. This can only produce an explicit timeout, never acceptance
of an incomplete simulation: the source end time and every completeness
check stay fixed. A power loss consumes the reserved cap. Resume never
erases it. No run may exceed 20 minutes or total computing exceed three
hours. This amendment was written before any controlled outcome existed.
