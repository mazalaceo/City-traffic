"""Facts about the junction "Ikh Mongol": Ikh Mongol Uls street x Niislel Khuree avenue.

Every number has a tag: VERIFIED (official document), REPORTED (a report says it in general),
MAPPED (OpenStreetMap, not checked on the street) or ASSUMED (our own choice).
Source of the VERIFIED facts: signal plan change decision of
2022-03-09 (a small, blurred picture of a table; see README for the digits that are hard to read).

The roads do not run exactly north-south and east-west. "North" here is the Ikh Mongol arm going
north-north-west, "east" the Niislel Khuree arm going east-north-east.
"""

NAME = "Их Монгол уулзвар (Их Монгол улсын гудамж x Нийслэл хүрээ өргөн чөлөө)"
LAT, LON = 47.89984, 106.93080

# The roads cars are on while arriving, per arm (used for queues). The slip roads count with their arm.
ARM_EDGES = {"W": ["w_in_a", "w_in"], "E": ["e_in"],
             "N": ["n_in_a", "n_in", "n_slip"], "S": ["s_in_a", "s_in", "s_slip"]}
EXIT_EDGE = {"W": "w_out_a w_out", "E": "e_out_a e_out", "N": "n_out", "S": "s_out"}
STOP_EDGE = {"W": "w_in", "E": "e_in", "N": "n_in", "S": "s_in"}   # the edge that ends at the stop line
ARM_NAME = {"W": "west", "E": "east", "N": "north", "S": "south"}

# Lanes at the stop line, kerb lane first: the arms each lane leads to. See connections.con.xml.
LANE_USE = {"W": [["S"], ["E"], ["E"], ["N"]],
            "E": [["N", "W"], ["W", "S"]],
            "N": [["S"], ["S", "E"]],
            "S": [["N", "W"]]}
# Right turns that use a slip road and never meet the light. MAPPED.
SLIP_MOVES = {"N-W": "n_in_a n_slip w_out", "S-E": "s_in_a s_slip e_out"}
SLIP_EDGES = ("n_slip", "s_slip")

SIGNALLED = sorted({a + "-" + b for a, lanes in LANE_USE.items() for dests in lanes for b in dests})
MOVEMENTS = sorted(SIGNALLED + list(SLIP_MOVES))       # written "from-to". No U-turns.

# The roads of each turn, from the far end of one arm to the far end of the other.
ROUTES = {m: " ".join(e for e in ARM_EDGES[m[0]] if e not in SLIP_EDGES) + " " + EXIT_EDGE[m[2]]
          for m in SIGNALLED}
ROUTES.update(SLIP_MOVES)

# Which movements have green in each of the 4 phases. VERIFIED (arrow drawings of the current plan);
# which side of the drawing is which street is our reading, see README.
PHASES = [
    ["N-E", "S-W"],                        # P1: the two left turns from Ikh Mongol, opposite
    ["N-S", "S-N"],                        # P2: Ikh Mongol straight, both directions
    ["E-N", "E-W", "E-S"],                 # P3: everything from the east
    ["W-S", "W-E", "W-N"],                 # P4: everything from the west
]

# Phase lengths P1..P4 in seconds. VERIFIED, but the picture is blurred; see README.
PLANS = {"00-06": [19, 31, 25, 25], "06-10": [25, 45, 35, 25], "10-17": [25, 48, 32, 25],
         "17-22": [25, 45, 35, 25], "22-24": [19, 31, 25, 25]}
YELLOW = 3                 # ASSUMED: inside each phase length, after its green
ALL_RED = 0                # REPORTED: JICA 2022 p. 117 says UB sets no all red (general statement)
LIGHT_OFFSET = 0           # ASSUMED: P1 starts at 07:45 (real cycle position unknown)

# Pedestrian crossings: (name, arm, line across the road, width). Positions MAPPED, size ASSUMED.
# They are drawn only. Pedestrians are NOT simulated (no counts exist).
CROSSINGS = [("cross_west", "W", [(-15.5, -17.0), (-15.5, 6.0)], 4.0),
             ("cross_east", "E", [(19.9, -6.5), (12.8, 12.2)], 4.0),
             ("cross_north", "N", [(-3.3, 23.8), (-19.3, 14.6)], 4.0),
             ("cross_south", "S", [(5.4, -22.9), (13.9, -18.6)], 4.0)]
# Which crossings walk in which phase (index 0 = P1), with green + flashing seconds. VERIFIED.
PED = {1: (["W", "E"], 9, 19), 2: (["N"], 8, 14), 3: (["S"], 8, 14)}

SPEED_FACTOR = "normc(1.0,0.1,0.2,2.0)"   # drivers differ a little in speed (SUMO default), ASSUMED
STEP = 0.5                                # seconds per simulation step (our choice)
LANE_CHANGE_SECONDS = 0                   # a lane change takes one step (SUMO default), ASSUMED
SMOOTH_SECONDS = 3                        # used with  --smooth-lane-changes , ASSUMED

# Vehicle types. SUMO's defaults except length and width. All ASSUMED until drivers are filmed.
CAR = dict(id="car", vClass="passenger", length="4.8", width="1.8", accel="2.6", decel="4.5",
           emergencyDecel="9", sigma="0.5", tau="1.0", minGap="2.5", speedFactor=SPEED_FACTOR,
           carFollowModel="Krauss")
BUS = dict(id="bus", vClass="bus", length="12.0", width="2.5", accel="1.2", decel="4.0",
           sigma="0.5", tau="1.0", minGap="2.5", speedFactor=SPEED_FACTOR, carFollowModel="Krauss")

# Where two lanes merge into one, the hand capacity method counts only one.
EXIT_LANES = {"N-S": 1}

# The list of facts that goes into the recording file, so the viewer can show it.
FACTS = [
    ("4 light phases, their order and lengths for five times of day", "VERIFIED",
     "Signal plan change decision of 2022-03-09. The picture is blurred. Newer plans are not known."),
    ("Which arm of the drawing is which street (the drawing is north-up)", "ASSUMED",
     "our reading of the compass, the written reason and the slip roads"),
    ("All red between phases: none (said about UB in general, not checked at this junction)", "REPORTED",
     "JICA 2022, p. 117"),
    ("Each phase ends with 3 s yellow; cycle position at 07:45", "ASSUMED", "our choice"),
    ("Lane counts: west 4, east 2, north 2, south 1; two right-turn slip roads", "MAPPED",
     "OpenStreetMap, not checked on the street"),
    ("Which east and north lane turns where; slip roads give way; lane widths, stop lines", "ASSUMED",
     "our choice"),
    ("Cars per hour for each turn", "ASSUMED", "MODEL ESTIMATE from the city model's trips; not counted"),
    ("Driver behaviour and vehicle sizes", "ASSUMED", "SUMO default values, car 4.8 m x 1.8 m"),
    ("Pedestrians are not simulated; turning cars never wait for them", "ASSUMED", "no data"),
    ("This simulation is NOT validated against real observations", "ASSUMED", "no observations yet"),
]

# The short bits SUMO makes inside a split or widening, and the approach road each one belongs to.
ADD_SPOTS = {":w_add": "w_in_a", ":n_split": "n_in_a", ":s_split": "s_in_a"}
