# Sceptical review protocol

ASSUMED review pass rule, declared before replay: rerun all 480 original
baseline SOFTWARE TESTS, in original group/seed order, with identical maps,
routes, end times, options and measuring code. Compare every archived car's
state, departDelay and timeLoss exactly, plus counts, warning messages and
collision places. Wall time and available memory may differ; their original
limits still apply. Expect identical measurements. A difference is a review
failure, not a reason to choose another seed or loosen a check.

The replay writes separate files, checkpoints each finished run, validates
source/code fingerprints on restart and retains failures. No refused repair
is admitted. No new city map or after comparison is authorized by this review.

Rerun all pytest cases, converter screens, twelve positive-control isolated
paths, trip translation and the saved-result audit. New regression cases must
cover departPos=max, non-finite/out-of-range positions, duplicate group IDs,
three-node grafts and refusal of chains whose outside width is unknown.

VERIFIED scope gaps to report regardless of replay: no physical proof of one
crossing; no accepted real-map join; no 480 after runs; no certification of all
578 candidates. Do not describe these deliverables as completion of the whole
brief. The additional all-priority-path rule was our conservative choice,
not a defect proved in TASK.md. Keep it intact for this fixed experiment.

AGENTS.md reserves .git writes to the runner. No workaround or commit attempt.
