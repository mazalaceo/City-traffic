# Lane counts, round 2

> **Chief engineer's check (1 January 2027).** I measured the distance between the two halves of five streets again with a separate script.
> Strong: Чингэлтэйн өргөн чөлөө and a short piece (about 90 m) of Ногоон нуурын гудамж; four lanes each way do not fit there even if the map lines are 2 m wrong.
> Weak: Товчооны зам (9.1 m, needed 9.6 m; a slightly misplaced line explains it). Ард Аюушийн өргөн чөлөө has room (21 m). So this does NOT show a fault in the whole city.
> Both corrected drawings are REJECTED (two places where cars join without anybody giving way; 132 and 122 collisions against 3). No map was changed. SOFTWARE TEST; no simulation has passed an exam.

Both drawings close the old gaps, but FAIL the new merge safety check. Do not use
them as corrected maps. Every replay is a SOFTWARE TEST, not city traffic; none
has passed an exam. The old 30 runs remain INVALID. Fresh results are separate.

MAPPED means OpenStreetMap, not a street observation. VERIFIED names a file/test
or requester verification. REPORTED means a public statement. ASSUMED means our
choice. Unknown road facts stay UNKNOWN.

The requester opened the city page dated 29 August 2024 and confirmed:
“Нэг км урттай, 14-16 метрийн өргөнтэй дөрвөн эгнээтэй”. This confirms the old
statement of four total lanes, 14–16 m, 1 km. Present street condition is UNKNOWN.

A lane link joins one lane to another. Internal lanes trace its path inside a
crossing. A request table says which conflicting link must wait. A seed fixes
random choices. A cut-out removes outside queues, blocked exits and route choice.

The two-lane drawing keeps old central lanes 1/2, renumbered 0/1. The flare drawing
keeps four lanes over the last ASSUMED 60 model metres before the southern light.
Version A on approach 1428339667#1 is ASSUMED: outer lanes turn, central lanes go
straight. It is authorized as a declared design, not established painted arrows.
Alternatives and a simple local question are in `evidence/approach_A_question.csv`
and `approach_A.json`. That street has signs (a) and (b); it is NOT corrected.

Paths now follow the represented OLD link, never the converter's new internal
shape. Shared-tangent cubic segments interpolate old vertices; smoothstep moves
the endpoints to the retained lanes. This makes the mathematical curve C1 (no
interior derivative kink). Samples use at most 0.5 m of old arc parameter; physical spacing after displacement can vary. Self-crossing
paths are rejected. New waiting splits use equal arc fractions. Length is sampled
arc length; speed is at most the old minimum and at most new length / old free
time. Thus old ideal driving time cannot decrease. The new flare fan has no old
path: it is straight at the unchanged model-road speed 16.67 m/s. This rule is
ASSUMED; it is not road evidence or a measured driver speed.

All represented ordered yielding pairs are checked: 1,030 for two and 1,046 for
flare, zero final differences. The converter changed 48 per drawing; old response
and conflict bits are restored. Every converter difference and reason is listed
in `*_converter_priority.json`. Mapping is in `*_path_mapping.json`. Signal
programs and external speeds stay unchanged. Both cut-outs load without warnings.
Lane ends meet within the unchanged 0.1 m gate. Physical safety still fails:
two previously independent streams now share receiving lanes without yielding.
Those two pairs are listed in `*_new_merges.json`; one is at the northern end.
No extra yielding or turn restriction was silently invented to make cars flow.

Read these compact files in `evidence/`:

- `questions_short.csv`: ten streets, sorted by flagged metres for sign b only.
  Metres are ASSUMED half of directed flagged lengths, not a surveyed corridor.
  From/to are bounds of flagged segment midpoint coordinates. Lanes each way,
  median centre distance, minimum needed (zero median strip) and map link are given.
  Line-placement error is UNKNOWN. Adding 1 m or 2 m to the measured separation
  is a sensitivity test, not a confidence bound. “Stays” means at least one flagged
  span remains, using the same 0.5 m margin; remaining metres are also shown.
- `lane_jumps_weak.csv`: weaker lane-jump-only flags, kept out of the short list.
- `lane_statements_comparison.csv`: three REPORTED excerpts compared with map-name
  candidates. All are “cannot place”: precise reported endpoints/bridge footprint
  are not established by street names. Candidate lane counts are shown, not used
  to fabricate contradictions. The named project statement file was absent;
  requester-provided excerpts were used. Originals were not fetched.
- `round2_summary.csv`, `round2_verdict.json`: fresh five-seed results. Collision
  failures block both candidates. `round2_collisions.csv` preserves each event.
- `runs/`, `study.json`, `verdict.json`: historical INVALID results, not overwritten.
- `*_bytes.json`: whole-map byte proof outside the explicit local edit scope.
  Byte identity outside that scope does not prove physical safety inside it.

Useful commands from the project root (all generated files stay here):

```sh
P=city/micro/network/lane_counts
python3 "$P/people.py"
python3 "$P/checks.py" two
python3 "$P/checks.py" flare
python3 -m pytest -q -o cache_dir=city/micro/network/lane_counts/work/pytest_cache "$P/test_lane_counts.py" "$P/test_round2.py"
```

The check commands currently exit 1 for unsafe merges. No new replay is allowed
until they pass and the current whole-map byte proof matches. `PLAN.md` records
the rules and expectation written before replay. `round2_results.py` only reads
finished records. One simulation runs at a time, one thread, with a 20-minute
limit and at least 4,000 MB available checked before each start. Finished records
are flushed to disk and saved atomically. No data download/install or city run.
Kept evidence is below 2 MB. Large own temporary files are removed after review.
The runner owns commits; `.git` stays read only.
