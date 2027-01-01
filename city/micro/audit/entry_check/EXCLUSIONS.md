# Audit setup failures

Every simulation here is a SOFTWARE TEST; no simulation has passed an exam.
These are failures of audit setup or recording, not new study verdicts.

VERIFIED six excluded short-link runs used the small one-car probe area rather
than the published demand area. The original demand boundary is all centres
within 600 m (`network/short_links/inventory.py:108-115`, relative to
`city/micro/`). The wrong setup scheduled 1,474 visits at Sambuu and 955 at
Zaluu in each of seeds 42016, 43016 and 44016. The retained original Sambuu
morning-16 demand record schedules 5,328 visits. Those are different inputs.
No study verdict is drawn from the six wrong-area runs.

VERIFIED those inputs and checkpoints were moved into audit-owned
`.work/invalid_short_links/`, with a reason file. They are outside the valid
checkpoint loader and final measurements. Corrected runs rebuild the original
600 m area; they do not reduce demand or change a road to improve traffic.
VERIFIED corrected replays schedule 5,328 Sambuu and 5,171 Zaluu visits in
each of the three seeds. These six valid checkpoints replace the excluded six.

VERIFIED the initial reported-light recorder failed after its first N_s42
baseline simulation. It called the plain XML reader on the original compressed
full-network file while collecting lane lengths. The exact error was
`ParseError: not well-formed (invalid token): line 1, column 0`.
No completed measurement checkpoint was saved. The original running batch
still used that recorder; the later batch uses `measure_reported.py`, whose
gzip reader has data-free tests. This changes reading of lengths, not a map,
schedule, SUMO option or study check. The valid matrix reruns this record.
