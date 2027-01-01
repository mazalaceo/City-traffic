# Method 1 arm queue

ASSUMED: SOFTWARE TEST only. No simulation has passed an exam.
The chief engineer's current runner instructions authorize 1–3 simultaneous
simulations, three-hour wall limits and a 1.2 GB result-folder ceiling.
Each simulator still uses one thread, fixed trips and fixed one-second steps.

Start from the root of a fresh, persistent repository copy of the final revision:

```sh
export PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
python3 city/micro/learn/sequences/run.py /tmp/method-result --jobs 3 --data "$HOME/data"
```

ASSUMED: choose a fresh result folder for a new comparison. It may be outside
the repository. The default data directory is the current account's data folder.
Repeat the exact command after a stop. Code, maps, demand and method are locked
by their file identities; changing them requires a new comparison. Keep the
repository copy at the same place until the comparison and judgement finish.
Data and the repository need not be inside the result folder. No installations
or network are needed. Do not prepend /opt/pylib: its NumPy conflicts with Numba.

VERIFIED (source and tests): seeds 101–120, F then D for each seed, form the
ordered arm queue. Each arm has 12 learned mornings starting without memory;
10, 11 and 12 are measured. Workers take free arms independently. One queue
owns a result folder, with a separate lock for each arm. The queue lock and
arm lock survive in owned child processes; judgement refuses active locks.
A worker killed by signal 9 is recorded and retried when its arm becomes free.
Signal-9 retries are bounded at five; reaching that bound requires review.

VERIFIED (source and tests): start gates require 3,500 MB available memory
and more than 2.5 GB free disk. If short, log once and check every 30 seconds.
The scheduler additionally reserves 768 MB for learner initialization.
Waiting spends no crash retry and suspends the computing-time watchdog. Three hours, folder ceiling, a signal stop,
allocation/disk exhaustion and signal 9 are housekeeping, not failed.json.
They preserve the last checkpoint and leave the arm available for restart.
Only a SUMO nonzero exit, fatal log or failed output check spends a crash retry.
Two crashes with the same morning seed terminate that arm; no replacement seed.
Unexpected learner errors stop for review rather than manufacturing a crash.
A checkpoint is saved driver memory. An interrupted morning repeats from the
last finished checkpoint with the same simulator seed (seed * 1000 + morning).

VERIFIED (source): the folder ceiling is 1.2 GB. Startup prints the expected
retained total from the saved smoke measurements. It is an estimate, not a
promise about later learned routes or standing events. The latest two-map smoke gives
317,413,140 retained bytes for 40 arms with three measured mornings each;
raw files/checkpoints and later standing-event growth are additional. Completed arms retain less than 20 MB;
measured evidence is never discarded to fit. Only owned raw files are removed.
Receipts (lists of finished files and identities) are flushed before deletion.

VERIFIED (recorder tests): the supplied stands/counter.py and runner.py are
copied unchanged. Their pipe reader is adapted by recorder.py because the
supplied execute API hard-caps its watchdog at 1190 s and expects plain XML.
Measured days alone add read-only FCD recording. All days use precision 17 so
recorded and plain numeric trip fields agree exactly. The added fcd device
label is metadata; all other trip attributes and lifts match in the tiny proof.
standing.json contains unique car IDs; stands.jsonl.gz contains all stand events.
The counter preserves road-crossing continuity and splits spans at lifts.
A pipe streams bytes without saving the full per-step recording. XZ compresses
plans; gzip compresses tripinfo and logs losslessly. Tripinfo is repacked after
SUMO closes. Canonical outcome hashes exclude timestamps and computing time
but cover every car record and all saved arrays/non-timing checkpoint metadata.

For another map, use the same ordinary road names as v25p and reuse F:

```sh
python3 city/micro/learn/sequences/run.py /tmp/next-result --jobs 3 --data "$HOME/data" --reference /tmp/method-result --net-new /tmp/new.net.xml.gz --maps-tried 2
```

VERIFIED (reference tests): the reference must be judged and have all 20 F arms
finished. Original locks, receipts, output identities, seeds, cars, departures
and ends are checked. F evidence is copied unchanged with an import provenance
record; only D runs. The new map's ordinary road-ID set must equal v25p's.
The count of maps tried is frozen separately from the statistical policy.
Changing reference/inputs/count on restart is refused. Keep source references
and their original repository copies available for validation and judgement.

```sh
python3 city/micro/learn/sequences/status.py /tmp/method-result
python3 city/micro/compare/method1.py /tmp/method-result
```

VERIFIED (privacy tests): status prints finished mornings, sides, recorded time,
waiting/errors and an estimated finish. It never displays traffic measures,
even by echoing error payloads. Current/setup time may be absent; estimates
assume equal future costs and use the configured number of workers.
The judge runs once after all pairs are terminal. Main delay decides acceptance;
secondary measures can only reject. Old verdicts remain unchanged.

Tests and disposable city proof (never a statistical comparison):

```sh
python3 -m pytest -q city/micro/compare city/micro/learn/sequences --basetemp=/tmp/method-tests -o cache_dir=/tmp/method-cache
python3 city/micro/learn/sequences/run.py /tmp/method-smoke --jobs 2 --data "$HOME/data" --proof
```
