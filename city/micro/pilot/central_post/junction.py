"""Facts about the junction "Tov shuudan" (Central Post Office): Peace Avenue x D.Sukhbaatar / Chinggis Ave.

Every number has a tag: VERIFIED (official document), REPORTED (a report says it in general),
MAPPED (OpenStreetMap, not checked on the street) or ASSUMED (our own choice).
Source of the VERIFIED facts:
Traffic Control Center annual report 2022, p. 42 (signal decision of 2022-05-05).
"""

NAME = "Төв шуудангийн уулзвар (Peace Avenue x D.Sukhbaatar / Chinggis Avenue)"
LAT, LON = 47.91677, 106.91625

# The arms of the junction and the roads cars use (from the far end to the stop line).
ARM_EDGES = {"W": ["w_in_a", "w_in"], "E": ["e_in_a", "e_in_b", "e_in"],
             "N": ["n_in"], "S": ["s_in_a", "s_in_b", "s_in"]}
EXIT_EDGE = {"W": "w_out", "E": "e_out", "N": "n_out", "S": "s_out"}
STOP_EDGE = {"W": "w_in", "E": "e_in", "N": "n_in", "S": "s_in"}   # the edge that ends at the stop line
ARM_NAME = {"W": "west", "E": "east", "N": "north", "S": "south"}

# Lanes at the stop line, kerb lane first: the arms each lane leads to. MAPPED (OSM turn lanes).
LANE_USE = {"W": [["S"], ["E"], ["E"], ["E"]],
            "E": [["N"], ["W"], ["W"], ["S"], ["S"]],
            "S": [["E"], ["N"], ["N"], ["W"]],
            "N": [["W"], ["S"], ["S"], ["E"]]}

# Every movement allowed here, written "from-to". West-to-north does not exist. No U-turns.
MOVEMENTS = sorted({a + "-" + b for a, lanes in LANE_USE.items() for dests in lanes for b in dests})

# Which movements have green in each of the 4 phases. VERIFIED (the arrow drawings, current plan).
PHASES = [
    ["W-E", "W-S", "E-W", "E-N"],          # P1: west straight+right, east straight+right
    ["E-W", "E-N", "E-S", "S-E"],          # P2: east all three, south right
    ["S-W", "S-N", "S-E"],                 # P3: south left, straight, right
    ["N-W", "N-S", "N-E", "E-N"],          # P4: north all three, east right
]

# Phase lengths P1..P4 in seconds for the five times of day. VERIFIED. Each row is one day plan.
PLANS = {"00-06": [35, 18, 34, 23], "06-10": [53, 17, 46, 24], "10-17": [56, 18, 41, 25],
         "17-22": [57, 18, 39, 26], "22-24": [35, 18, 34, 23]}
YELLOW = 3                 # ASSUMED: inside each phase length, after its green
ALL_RED = 0                # REPORTED: JICA 2022 p. 117 says UB sets no all red (general statement)
LIGHT_OFFSET = 0           # ASSUMED: P1 starts at 07:45 (real cycle position unknown)

# Pedestrian crossings: (name, arm, line across the road, width). Positions MAPPED, size ASSUMED.
# They are drawn only. Pedestrians are NOT simulated (no counts exist).
CROSSINGS = [("cross_west", "W", [(-45.0, -8.2), (-45.0, 15.2)], 5.0),
             ("cross_east", "E", [(31.0, 20.5), (33.5, -22.0)], 5.0),
             ("cross_north", "N", [(-5.0, 26.5), (14.0, 26.5)], 5.0),
             ("cross_south", "S", [(-21.5, -42.5), (0.5, -43.5)], 5.0)]
# Which crossings walk in which phase (index 0 = P1), with green + flashing seconds. VERIFIED.
PED = {0: (["N", "S"], 14, 16), 2: (["W", "E"], 20, 10), 3: (["W"], 3, 17)}

SPEED_FACTOR = "normc(1.0,0.1,0.2,2.0)"   # drivers differ a little in speed (SUMO default), ASSUMED
STEP = 0.5                                # seconds per simulation step (our choice)
# How a lane change is drawn. 0 = SUMO's default: the car moves to the next lane in one step.
# 3 = it slides over 3 seconds; then SUMO lets sliding cars cut through their neighbours (it has no
# side-by-side gap check), which our overlap test catches. See README, "Lane changes".
LANE_CHANGE_SECONDS = 0
SMOOTH_SECONDS = 3                        # used with  run.py --smooth-lane-changes , ASSUMED

# Vehicle types. Car values are SUMO's defaults except length and width. All ASSUMED until drivers are filmed.
CAR = dict(id="car", vClass="passenger", length="4.8", width="1.8", accel="2.6", decel="4.5",
           emergencyDecel="9", sigma="0.5", tau="1.0", minGap="2.5", speedFactor=SPEED_FACTOR,
           carFollowModel="Krauss")
BUS = dict(id="bus", vClass="bus", length="12.0", width="2.5", accel="1.2", decel="4.0",
           sigma="0.5", tau="1.0", minGap="2.5", speedFactor=SPEED_FACTOR, carFollowModel="Krauss")

# The list of facts that goes into the recording file, so the viewer can show it.
FACTS = [
    ("Light phases, their order and lengths for five times of day", "VERIFIED",
     "Traffic Control Center annual report 2022, p. 42. Newer plans are not known."),
    ("All red between phases: none (said about UB in general, not checked at this junction)", "REPORTED",
     "JICA 2022, p. 117"),
    ("Each phase ends with 3 s yellow; cycle position at 07:45", "ASSUMED", "our choice"),
    ("Lane counts and turn lanes at the stop lines", "MAPPED",
     "OpenStreetMap; agrees with the plan drawing. The 2022 photo cannot settle the south arm."),
    ("Lane widths, stop line positions, crossing sizes", "ASSUMED", "read roughly from the 2022 photo"),
    ("Cars per hour for each turn", "ASSUMED", "MODEL ESTIMATE from the city model's trips; not counted"),
    ("Driver behaviour and vehicle sizes", "ASSUMED",
     "SUMO default values, car 4.8 m x 1.8 m"),
    ("A lane change happens in one half-second step, not as a slow slide", "ASSUMED",
     "SUMO default; the slow slide made cars overlap"),
    ("Pedestrians are not simulated; turning cars never wait for them", "ASSUMED", "no data"),
    ("This simulation is NOT validated against real observations", "ASSUMED", "no observations yet"),
]

# The short bits SUMO makes where a lane is added, and the approach road each one belongs to.
ADD_SPOTS = {":w_add": "w_in", ":e_add4": "e_in_b", ":e_add5": "e_in",
             ":s_add3": "s_in_b", ":s_add4": "s_in"}

SATURATION_HEADWAY = 2.0     # seconds between cars per lane in a standing queue, textbook value, ASSUMED
