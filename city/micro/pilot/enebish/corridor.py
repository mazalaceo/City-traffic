"""Facts and choices for the corridor Bayanburd roundabout - L.Enebish avenue - Eh nyalhas junction.

VERSION 4.2s, NOT VERIFIED. Every number has a tag: VERIFIED (official document), REPORTED, MAPPED
(OpenStreetMap, not checked on the street) or ASSUMED (our own choice).
"""

NAME = "Баянбүрд - Л.Энэбишийн өргөн чөлөө - Эх нялхас (corridor, unverified)"
LAT, LON = 47.92338, 106.88974          # junction 1 (Eh nyalhas); all map metres are counted from here

# ---- which part of the city map belongs to the corridor (our choice) ------------------------
AXIS = [(-250, -55), (0, 0), (461, 220), (1110, 530)]     # middle line of the avenue, metres. MAPPED
NEAR_AXIS = 110                         # roads within this of the middle line. ASSUMED
RING = (1137, 556)                      # middle of the Bayanburd roundabout. MAPPED
NEAR_RING = 120                         # ASSUMED
ARM_IN_M, ARM_OUT_M = 500, 200          # length of the roads leading in and out. ASSUMED

# ---- the two lights --------------------------------------------------------------------------
# Junction 1: VERIFIED that it has a light (JICA 2022 table 3.16; TCC 2023 p.4-5).
# Junction 2: VERIFIED that TCC has a light at "Tasgany ovoo" on this avenue (2022 p.54, 2023 p.5);
# that this is THIS map junction is ASSUMED (the only signal-like junction near that landmark).
# Bayanburd roundabout: no light here (ASSUMED; the reports disagree). Ring cars go first (ASSUMED).
LIGHTS = {"J1": "cluster_2531768604_5610483518_5610483519_947444122",
          "J2": "cluster_4265853627_4265853628"}
ROAD = {  # short names for the roads that arrive at / leave the lights (ids of the city map)
    "j1_east_in": "1528252078",     # avenue, arriving from the west, driving east
    "j1_west_in": "386643952#5",    # avenue, arriving from the east, driving west
    "j1_north_in": "587347976#1", "j1_south_in": "441135502#0",
    "j1_east_out": "1191585930#1", "j1_west_out": "1191585932#1",
    "j1_north_out": "587347975#0", "j1_south_out": "24994381",
    "j2_east_in": "1528252073#1", "j2_west_in": "198492224#2",
    "j2_north_in": "-1528252077#1", "j2_south_in": "134370647#2",
}
APPROACH_NAMES = {"j1_east_in": "junction 1, avenue from the west", "j1_west_in": "junction 1, avenue from the east",
                  "j1_north_in": "junction 1, from the north", "j1_south_in": "junction 1, from the south",
                  "j2_east_in": "junction 2, avenue from the south-west", "j2_west_in": "junction 2, avenue from the north-east",
                  "j2_north_in": "junction 2, from the north-west", "j2_south_in": "junction 2, from the south-east"}

# A dedicated left-turn lane where there is a left arrow: we remove "straight on" from the leftmost
# lane (next to the middle of the road) of the avenue at junction 1. ASSUMED (no lane markings are mapped).
REMOVE_CONNECTIONS = [("j1_east_in", "j1_east_out", 2), ("j1_west_in", "j1_west_out", 2)]

# ---- declared repairs, each one can be switched off (run.py --without NAME) --------------------
REPAIRS = ("limits", "join", "loops", "shift", "spot", "ring", "split", "ends", "paths")
# join: short pieces between two split/join points, taken out so that their two ends become one point
JOINS = {"587347976#0": "the 4 m weave: cars would have to swap lanes in it",
         "441122070#4": "0.32 m long: no car fits, left over from the map conversion",
         "356298483#2": "0.20 m long: no car fits, left over from the map conversion"}
# what the shift below leaves of this road: under 1 m, with a lane that leads nowhere. Its far end
# stays where it is, because the shifted side road ends there.
SHIFT_SLIVER = "1191585930#2"
# loops: no list here. Trips that leave a road and come back although the straight way is no slower
# on an empty road stay on the road: the general rule of ../../network/working_v2/loops.py.
# spot: at these lights a waiting left-turning car stands back, clear of every path it gives way to
# (the "Wall" rule of ../../network/junction_repair).
SPOT_LIGHTS = ("J1",)
# ring, split (version 4): the roundabout and the split before junction 2, drawn by hand: bayanburd.py
# ends (version 4): trips that start or end on a ring or connector piece move to a normal road
CONNECTORS = ["332726687#0", "332726687#1", "1475201391"]      # short slip links beside the ring
EXIT_AFTER = {"1527901564#0": "198492224#0", "1527901564#2": "262059430",
              "58269120#1": "58269091"}                         # the road leaving the ring after a piece
# NOT switched on (run.py --ordinary-ends), tried in version 4.2 and it made things clearly worse: no trip may
# start or end on a ring piece or on a piece shorter than SHORT_M. It starts on the nearest ordinary road that
# leads there instead, or drives on to the nearest one. Same car, same second. ASSUMED
SHORT_M = 30.0
START_FROM = {"332726687#0": ["1447107119", "1527901564#0", "198492224#0"],     # old start: roads put before
              "356298478": ["386644347#2-AddedOffRampEdge"],
              "1546395017#0": ["1528152090"]}
END_ON = {"1527901564#0": ["198492224#0", "198492224#1"],                        # old end: roads put after
          "24994381": ["1191585933#0"]}
SHARE_SEED = 1              # load steps: one fixed random order of the cars, so the steps are nested
# shift: side roads that are drawn on top of the road they merge with.
# road: (the point where they meet, metres to the right; minus = left). Metres = smallest 0.5 m step that
# leaves 2.8 m between lane centres (measured on the built map, see the test).
SHIFTS = {"587347974": ("2531768617", 5.5), "427358482#0": ("4265853632", 7.0),
          # version 4.1: the other places the whole-map test named (roads drawn on each other)
          "356298475": ("2498203595", 3.0),
          "356298478": ("2086224554", 1.5), "696495982": ("6540676401", 2.0)}

# paths (version 4.2): these turns are drawn by hand as straight lines. The converter drew S-bends that pinch
# two lanes into each other (0.96 m and 1.63 m apart; a car is 1.8 m wide). ASSUMED
STRAIGHT = [("587347974", "1191585930#3"), ("1527901564#0", "198492224#0")]

# Who goes first where the avenue and Их тойруу join, just before the south roundabout entry (version 4.2
# traced the choking there). NOT KNOWN: OpenStreetMap holds no sign. So it is a scenario (run.py --merge), not
# a repair, and none is chosen for its result. M1 stays until someone has looked at the street. All ASSUMED
MERGE_NODE = "13533679509"
MERGES = {"M1": "the avenue gives way (the converter's choice; also give way to the right, without signs)",
          "M2": "Их тойруу gives way",
          "M3": "the two take turns, one car each"}
M2_LOWER = ("356298475", "11")          # Их тойруу arriving: road priority below the avenue's 12

# Phases: (name, the (from, to) pairs with green). None as "to" = every turn from that road.
# The order at junction 1 (left arrow, then straight) is VERIFIED for 2023 (TCC p.34). Current plan unknown.
PHASES = {
    "J1": [("avenue left arrow", [("j1_east_in", "j1_north_out"), ("j1_west_in", "j1_south_out")]),
           ("avenue straight and right", [("j1_east_in", "j1_east_out"), ("j1_east_in", "j1_south_out"),
                                          ("j1_west_in", "j1_west_out"), ("j1_west_in", "j1_north_out")]),
           ("side roads", [("j1_north_in", None), ("j1_south_in", None)])],
    "J2": [("avenue", [("j2_east_in", None), ("j2_west_in", None)]),
           ("side roads", [("j2_north_in", None), ("j2_south_in", None)])],
}
# Green split rule, fixed before any run: green in proportion to the number of stop-line lanes a
# phase serves (never from our car numbers, which are only model estimates). ASSUMED.
PHASE_LANES = {"J1": [2, 4, 4], "J2": [6, 4]}
# Cycle rule, fixed before any run. Published 2022 plans of two OTHER junctions (TCC report p.42):
# current 06-10 cycles 130 s and 140 s -> base = their median 135 s; short = the shortest cycle in
# any of those tables (100 s), long = the longest (140 s). Using them here is ASSUMED.
CYCLES = {"base": 135, "short": 100, "long": 140}
YELLOW = 3                  # ASSUMED (same as the pilot junctions)
ALL_RED = 0                 # REPORTED: JICA 2022 p. 117 says UB sets no all red. Switch: --all-red 2
OFFSET = 0                  # ASSUMED: both lights start their first phase at second 0

# ---- demand and timing ------------------------------------------------------------------------
CLOCK_START = "08:00"       # ASSUMED: the clock at second 0 (the frozen scenario is "one morning hour")
DEMAND_END = 3600           # the frozen scenario's departures stop here
FILL_SHARE = 0.95           # warm-up rule, see demand.fill_time. ASSUMED
SIM_END = 5400              # the run stops 30 minutes later; cars due after it are counted and reported
TRACE_SECONDS = 900         # length of the recording

# ---- cars (the same values as the two pilot junctions; all ASSUMED) ----------------------------
STEP = 0.5
LANE_CHANGE_SECONDS = 0
SPEED_FACTOR = "normc(1.0,0.1,0.2,2.0)"
CAR = dict(id="car", vClass="passenger", length="4.8", width="1.8", accel="2.6", decel="4.5",
           emergencyDecel="9", sigma="0.5", tau="1.0", minGap="2.5", speedFactor=SPEED_FACTOR,
           carFollowModel="Krauss")
CROSSINGS = []              # no pedestrian crossings are drawn or simulated
