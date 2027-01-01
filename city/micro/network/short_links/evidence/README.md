# Kept evidence

All counts are **VERIFIED SOFTWARE TEST** observations against the named
source files or commands. Spatial definitions, cut boundaries, width envelopes
and the reference for delay are **ASSUMED** in `../PLAN.md` and `../README.md`.
No simulation has passed an exam. Physical street conditions remain UNKNOWN.

- `short_links.csv`: each qualifying directed edge, source lane lengths,
  junction-centre distance, model controls, lanes, widths, ten morning car
  counts, and definite/possible 50 m lift counts. A car is counted once per
  edge per morning; repeat visits do not create extra cars in this inventory.
- `inventory.json`: per-morning lift denominators and deduplicated union
  bounds. The same event may appear in multiple CSV neighbourhoods, so rows
  cannot be added to obtain a share.
- `inputs.json`: checksums of the source city map, all thirty N logs and all
  ten N route mornings. The translation audit also fingerprints D routes.
- `source_site_lifts.json`: every logged source event on a lane inside or
  approaching a named site. This is a lane category, not a measured location.
- `*_boundary.json`: the fixed 600 m node selections for demand cut-outs.
- `*_paths.json`: all local edge paths and initial entry-lane variants for
  the one-car trials, not only the paths used in a convenient morning.
- `drawings.json`: width inputs, free and drawn lengths, lane-path failures,
  unequal lamp sequences, local signal findings and city outside-byte proofs.
- `*_patch.json`: source-fingerprinted replacements and additions. These
  recreate REJECTED inspection maps. They are not accepted modifications.
- `*.svg`: visual comparisons of original and rejected geometry; all
  alternative junction outlines and paths are ASSUMED constructions.
- `isolation.json`, `isolation.csv`: all one-car results, source fingerprints,
  seeds, commands, available memory and process durations. Cars run separately
  in a deterministic order; the light clock continues between trials.
- `demand_runs.json`: all thirty TODAY cut-out runs, each with its exact local
  command, input and output fingerprints, memory check and observations.
  Continuous standing counts one-second observations below 0.1 m/s, including
  internal lanes; timing has one-step uncertainty. A car absent from the road
  is not silently treated as finished. `not_inserted` counts due cars still
  outside at the horizon; it does not count all earlier insertion delays.
  Delay is elapsed scheduled-to-finish time above the declared full-edge
  posted-speed reference. For unfinished cars the observed lower bound is
  retained and `delay_upper_s: null` explicitly means unbounded, never zero.
  `overlap_status/data/messages` are the existing overlap check's unchanged
  output, including coverage, interpolation and SUMO collision requirements.
- `reproduction.json`: the predeclared necessary reproduction gate, based
  on 300 s stops on source failure lanes. It does not prove an identical cause.
- `loads.json`: zero-step city loads of source and inspection maps, inherited
  and new messages, exit status and independent incident-road field checks.
- `translations.json`: all fifteen learned route mornings, for each drawing
  and site; changed car counts, unmappable endpoint/edge routes and source
  invalid-route counts. Lane and light acceptance are separate requirements.
- `restore.json`: independent re-materialization of all four rejected city
  maps from the kept patches, including outside-byte proofs.

Large maps, source cut-outs and recordings are reproducible temporary files.
They are removed after validation to keep the retained evidence below 2 MB.
No files from the supplied data are edited or deleted. A checksum fingerprints
one actual file; gzip timestamps can make separately packed copies differ,
while the verified unchanged XML bytes remain equal.

Review outputs: `review_comparison.json` compares original and rerun observables,
records code fingerprints and lists every changed local stop-history case.
`review_tests.json` retains the pytest rerun totals. The corrected local history
can contain multiple lane records per car; its car total is deduplicated.
`insertion_wait_300s` counts all due visits whose insertion wait reaches 300 s,
including those already inserted and those still outside at the end.
Same-case reproduction screening is stricter than the initial interpretation;
it is not evidence that the exact old gate was fixed before those first runs.
