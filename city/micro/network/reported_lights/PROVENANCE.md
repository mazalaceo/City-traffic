# Where the existing map lights came from

VERIFIED (`working_v2/build.py`, `lights.py`, `streets/local_streets.py`): the
builder inherits benchmark lights, joins selected junctions, and adds lights
from an external evidence table only when its verdict is `CONFIRMED signal`.
The external table itself is not supplied here and was not searched for.
The converter options include `--tls.guess-signals`, `--tls.join` and actuated
default programmes. These options and source tags can explain a mechanism;
they do not prove the history of an individual controller.

VERIFIED (`working_v2/lights.py:EXTRA`): the builder explicitly records a light
at Хасбаатар / Эх нялхас, 47.92687, 106.88729, citing TCC 2023 pages 4–5.
That is a REPORTED light and a stored location candidate, not a new street
observation. The hospital-centre proximity search must respect “northwest”;
the nearest intersection in another direction is not a valid match.

VERIFIED (`working_v2/lights.py:ONE_JUNCTION`, `BASE_PLAN_LIGHTS`):
`joint_120myangat` deliberately joins three junction parts and replaces a
14-phase generated programme with a simple assumed approach sequence. Its
timing is ASSUMED, even if the light's existence has a source.

VERIFIED (`evidence/controllers.csv`): every supplied v25p controller serving
a motorway, trunk, primary, secondary or tertiary road is screened against source signal
and crossing-signal tags and the reported location candidates. Main
roads are included even where they have no street name. The source screen
uses membership in a joined-node name or an ASSUMED 65 m proximity.
Joined IDs ending in “more” omit some source members. A close source can be
unrelated; a missing source can reflect omission from the supplied extract.

UNKNOWN: the exact original source of each controller in `unattributed.csv`.
Their nearby-benchmark status is listed, not inferred from an ID spelling.
The original evidence table and intermediate build products are unavailable;
this work does not reconstruct them or claim that a light was invented.
Nothing is removed for lack of evidence. The local question is whether each
of those locations currently has a light and which junction parts it controls.
