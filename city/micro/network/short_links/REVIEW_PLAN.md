# Review pass rules, before rerunning

ASSUMED review rules for SOFTWARE TESTS only; no exam has been passed.
Keep the original PLAN unchanged as the historical pre-run document.

Rerun every pytest case, all six one-car batches (126 trials), all thirty
TODAY demand cases, four drawing constructions/byte proofs, five city loads,
all fifteen route mornings against four drawings, and all four restorations.
Use the original boundaries, demand, departure times, seeds, horizon and SUMO
options. No new repair simulation can pass a failed structural gate.
Expect inventory, structural failures, route counts, one-car results and
nonlocal demand metrics to repeat. Changed clocks and available memory are
not outcomes. Raw XML hashes include timestamps and need not repeat.

The review found a recorder fault: a car's first remote long stop hid later
local long stops. Keep first observations of every local lane after a 300 s
continuous stop; count each car once in the local total. Expect local counts
and lane matches may increase, without changing traffic. Reset the standing
clock across missing seconds. Reject duplicate trip output. Add the missing
count of visits with at least 300 s insertion delay, including unfinished ones.
Regression fixtures must expose a remote stop followed by a local stop,
a missing-time gap, and duplicate trip records. All old assertions remain.

Compare every original observable to the rerun; report differences, including
null results. A matching lane is a necessary screen, not proof of the same
blocking cause. ROOM rectangles are an assumed construction, not a minimum
geometry proof. The JOINED trials are failed implementations, not proof that
all joined representations are impossible. Correct claims to that scope.

Continuation after interruption: twelve completed demand cases have complete
corrected-recorder summaries. Retain them only when reconstructed command,
network fingerprint, local route fingerprint and demand counts agree; reject
legacy records lacking insertion-wait accounting. Run the remaining eighteen,
then audit the combined thirty. This is continuation of the same review, not
a claim that the retained twelve were executed a second time after interruption.
