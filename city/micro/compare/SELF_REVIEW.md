# Requirement audit after the chief engineer's review

ASSUMED scope: SOFTWARE TESTS only; no simulation has passed a traffic exam.
This audit supersedes the earlier single-worker handoff. Exact executed commands
and measurements are in REPORT.md and the named JSON receipts.

| Requirement | Current evidence and limitation |
|---|---|
| TASK 1: one sequence, three measured mornings | VERIFIED (method1 and known-truth tests): 20 outer groups, three paired inner draws, sequence-level sign checks. |
| TASK 1: duplicate, excluded, missing, extra seeds or split mornings | VERIFIED (method and file tests): production seeds are exactly 101–120; malformed inputs refuse. |
| TASK 1: matching cars, times and translated ends | VERIFIED (make.matched, check_pair, morning and city proofs): same scheduled car IDs and departure times; control.py translates ends. |
| TASK 1: changed files or second judgement | VERIFIED (file tests): code, map, method, inputs and outputs have identities; one judgement per result folder. This guards accidents, not replacement of all manifests. |
| TASK 1: main measure and secondary veto | VERIFIED (known-truth tests): delay accepts; either secondary can reject; zero reference events remain unjudged. |
| TASK 1: absolute counts, shares and diagnostics | VERIFIED (fixtures/source): morning, sequence and overall summaries; standing IDs require a receipt. Missing standing evidence stays UNKNOWN. |
| TASK 1: old tools and verdicts | VERIFIED (diff/full compare tests): original inference/tool code and retained old verdicts are unchanged. |
| TASK 2: sample of full tables | VERIFIED (prior and current city proofs): 26,352 of 87,841 trips, without replacement; matching attributes and translated ends. |
| TASK 2 / chief 1: concurrency and order | VERIFIED (dispatch tests/source): default 3, choices 1–3, independent processes, F/D next to each other per seed. |
| TASK 2 / chief 1: resource waits | VERIFIED (resource tests/source): available memory >=3,500 MB; disk >2.5 GB; log once and wait 30 s. Dispatcher additionally reserves 768 MB for initialization. Waiting suspends the watchdog. |
| TASK 2 / chief 1: locks | VERIFIED (lock/native-child tests): queue owner per result folder, arm lock per worker; child processes inherit locks; judging refuses active work. Orphan engines retain a job slot. |
| TASK 2 / chief 2: stops and crashes | VERIFIED (timeout, exit-classification and restart tests): three hours; resource and signal stops are housekeeping; only diagnosed simulation/output crashes spend the one retry. A second crash is terminal, including a stop at that boundary. |
| chief 2: signal 9 | VERIFIED (live two-arm test and bounded-retry fixtures): worker SIGKILL is recorded and retried without failed.json; signal 9 of the engine or recorder has the same classification. Five recorded kills require review. |
| TASK 2 / chief 3: retained output | VERIFIED (archive tests/source): receipts precede cleanup; completed arms must be below 20 MB; folder ceiling 1.2 GB. Updated smoke-based forecast 317,413,140 bytes excludes live files/checkpoints/standing growth. Full learned storage remains UNKNOWN. |
| TASK 2 / chief 4: recorder | VERIFIED (byte comparisons/tiny SUMO test): supplied README, counter.py and runner.py copied unchanged; adapter uses the pipe reader on mornings 10–12 only. All trip attributes except the added fcd device label, and lifts, match with/without recording. |
| chief 5: independent repository copy | VERIFIED (chief_smoke.json): separate repository location, explicit external --data, external result folder. The copied code stays fixed throughout its run. Keep copies/references available until judgement. |
| TASK 2 / chief 6: status privacy | VERIFIED (finished-morning/error/wait fixtures): only progress, side, time, errors, waiting and estimate; traffic fields and error payloads never appear. Current/setup time may be absent. |
| TASK 3: truth and corruption cases | VERIFIED (pytest): equal, worse, better, secondary veto, zero events, missing cars, duplicate seeds, edited files. |
| TASK 3 / chief 7: power | VERIFIED (chief_power_fast.json): 300 trials, 4,000 draws, both empirical populations, all five ratios. At 1.25 ACCEPTED=0/300 each (bound .087749); at 1.40 most trials are INCONCLUSIVE. ASSUMED empirical model cannot guarantee future population power. |
| TASK 3: restart identity | VERIFIED (live tiny restart test): byte identities cover car records, saved arrays/non-timing metadata, XZ plans and details. Raw timestamps and computing-time fields are excluded. |
| TASK 4: city smoke | VERIFIED evidence is recorded separately for each source version in review_smoke.json and chief_smoke.json; these are disposable one-morning SOFTWARE TESTS, never map judgements. |
| chief 8 / frozen method: reference reuse | VERIFIED (import/receipt tests): judged reference, all 20 finished F arms, same seeds/cars/departures/ends, original receipts, ordinary road-ID check for --net-new. Only D enters the new run queue. --maps-tried is frozen and always reported. No full later-map comparison was run. |

VERIFIED (scope/diff): source changes stay in compare/, learn/sequences/ and
explicitly authorized copied stands files; REPORT.md is the required exception.
METHOD_1.md, protected maps and old benchmark are unchanged. No demand, capacity,
jam, impatience or lift threshold was tuned. No withheld counts or exam data,
network, installation, remote or push was used. One-thread settings remain.
The chief's current authorization supersedes the runner's earlier one-job,
20-minute and 400 MB restrictions; other trials remain bounded software tests.

VERIFIED (commit restriction): .git is read only. The runner commits; no bypass.
REPORT.md gives test output, failed attempts, smoke-source differences and limits.

VERIFIED (final chief execution): 109 pytest cases passed in 74.71 seconds.
The live tiny CLI --jobs 2 test killed one worker with signal 9 and recovered
both arms in 17.16 seconds without failed.json. The two city engines overlapped
for at least 515.263 seconds; F/D morning time was 757.9/1196.0 seconds, retained
2,577,961/2,712,258 bytes, all 26,352 cars accounted. Disposable proof removed;
no real comparison exists. Snapshot code and later source differences are saved
in chief_smoke.json; the later changes passed the final suite.
