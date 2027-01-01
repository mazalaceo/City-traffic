# Learned recording plan, before pictures or reruns

ASSUMED selection rule. Use the 15 supplied N_s42 runs: learned mornings
16–20 and their chance1000 and chance2000 repeats. This is one explicitly
named cohort, not all building-demand mornings. N_s7 is a separate cohort;
D_s42 has main-road demand. Do not pool them or imply independent mornings.

ASSUMED display definition (counted using SUMO logs). For this display, a run “jams here” means
at least one logged lift on a lane internal to a named junction, or on a road
ending at that junction. This includes every logged lift reason. It does not
establish a permanent lock or a street condition. Resolve lane ownership from
v25p, including the two nearby junctions listed in TASK.md.

ASSUMED selection. Sort jammed runs by (local lift count, run folder name),
then choose index (count - 1) // 2, the lower middle. Record 720 consecutive
one-second samples, starting 600 seconds before its first local lift (bounded
by run start and end). This clock rule is fixed without pictures. It includes
the 300-second removal wait and preceding movement when the source permits.
For places two and three, choose the alphabetically first run with no local
lifts over its full morning. Use exactly the jammed clip's time window. “Calm”
means no local logged lifts; it does not promise no queue. If no such run exists,
report that limitation instead of choosing a misleading substitute.

ASSUMED pass rule and expectation. Replay the full original schedule and v25p
map, original seed, begin/end and all original behaviour settings, one process
and one thread, maximum 20 minutes. Preserve the original lift setting only to
repeat the failure, never as a repair. Require every lift's ID, lane, reason and
time over the full run to equal the original log, and require trip outcomes to
match. Record only the three small areas; no trip filtering. Expect exact
replay; any mismatch blocks shipment of that recording. Require each new packed
recording below 3 MB, 720 samples, marked diagnostic with source-backed jams,
and the offline runtime below 15 MB. Keep the comparison fingerprint check
unchanged. Expect different seeds to be refused. Offer explicit sequential
playback with an explanation. Run existing Node/browser checks and inspect
screenshots at 1280 and 390 pixels. All recordings remain SOFTWARE TESTS;
none has passed an exam. Map v25p is not accepted. Street causes stay unknown.
