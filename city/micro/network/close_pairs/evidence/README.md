# Compact evidence

All measurements are VERIFIED against the fingerprints in inventory.json.
These are SOFTWARE TEST inputs and outcomes, never street observations.
MAPPED centres come from OpenStreetMap through the imported v25p network;
merged/import-adjusted centres are proxies, not independent original OSM points.
Widths and geometric thresholds are ASSUMED (../PLAN.md). Reality is UNKNOWN.

- pairs.csv.gz: every unordered short pair, every direction's usable lengths,
  map classes, controls, modelled use, width estimates and previous-study overlap.
- groups.json.gz: connected groups, geometry category and complete street ways.
- inventory.json: counts, source fingerprints, named control and protected light.
- selection.json: frozen twelve groups and forty seeds, written before vehicles ran.
- gates.json: final static refusals; a refusal has no traffic implication.
- converter_attempt1.json: superseded batch attribution fault, retained for review.
- control.json: twelve isolated ways of the refused positive-control drawing.
- runs.json.gz and evaluation.json: completed baseline SOFTWARE TEST summaries.

Gzip is lossless compression; use Python's gzip module or gzip -dc to read it.
The groups table is a JSON list, not a new map. Empty v25x overlap means no
crossing or incident-arm match in the published recipe (repairs 8 and 10).
The actual v25x file was unavailable and was not reconstructed.

Each finished run also has a compact per-car archive and command, memory check,
and fingerprint record under ../.work/. Large raw trip and collision XML is
removed only after these files are saved. No unrelated file is removed.

control_priority.json retains the exact source/rejected request-table rows and
the two paths to which the rejected residential movement now yields. The
inspection trip translation and its 23 endpoint distances are in control.json.
No inspection output is admitted as a repaired traffic comparison.

commands.json.gz is written by the final audit. It retains each completed
run's exact arguments, working directory, input/measuring-code fingerprints,
available memory and native wall time. Relative paths refer to that recorded
working directory. audit.json records the independent total checks and the
locally queried SUMO version/binary fingerprint.

collision_places.csv.gz sums collision events by area, lane, recorded position
and type, and retains the seeds in which they occurred. No victim coordinate
or real street observation is inferred. The audit also recomputes each group
summary. Its floating-sum comparison uses ASSUMED numerical tolerances of
1e-12 relative and 1e-8 s absolute, solely for addition-order roundoff; integer
counts and the archived per-run delay sums must match exactly.
