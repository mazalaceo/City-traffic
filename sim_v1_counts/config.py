"""
config.py - EVERY input of the version-1 model lives in this one file.

How to read this file
---------------------
Each input is written as   NAME = P(value, source, why)

  value   the number (or list / dict of numbers) the scripts use
  source  WHERE the number comes from. It is always one of:
            "observed: <file> <record ids>"   - a real measurement in ../data/
            "derived: ..."                     - simple arithmetic on observed rows
            "ASSUMPTION"                       - our own choice, NOT measured
            "calibrated: ..."                  - chosen by scripts/calibrate.py
  why     one plain sentence explaining the choice

Demand numbers (traffic counts, vehicle mix, turning shares, observed travel
times) are NOT typed in here. Instead this file lists the *record ids* of the
rows in ../data/*.csv, and scripts/data_inputs.py reads the values from the CSV
files by code. That way anyone can check that the model uses exactly the
published numbers: open the CSV, find the id, compare.

The road geometry is SYNTHETIC (made up). The real Peace Avenue map
(OpenStreetMap) was not available on the computer this was built on.
"""


def P(value, source, why=""):
    """Bundle a value with where it came from. Scripts use P(...)['value']."""
    return {"value": value, "source": source, "why": why}


# =============================================================================
# 1. SIMULATED TIME WINDOW
# =============================================================================
# SUMO counts time in seconds. We use real clock time: 25200 s = 07:00.
SIM_BEGIN = P(7 * 3600, "ASSUMPTION",
              "Start at 07:00 so the road fills up before the hour we measure.")
DEMAND_HOURS = P([7, 8, 9], "ASSUMPTION",
                 "Vehicles are released 07:00-10:00 (3 hours of counted traffic).")
WARMUP_HOUR = P(7, "ASSUMPTION",
                "07:00-08:00 only fills the empty model road; results from it are not used.")
MEASURED_HOUR = P(8, "ASSUMPTION",
                  "08:00-09:00 is the hour we report (busy morning hour with counts).")
SIM_END = P(12 * 3600, "ASSUMPTION",
            "No new vehicles after 10:00; we keep simulating until 12:00 so the road can "
            "empty. Vehicles still inside or still waiting at 12:00 are reported, not hidden.")

# =============================================================================
# 2. OBSERVED DEMAND (read from ../data by scripts/data_inputs.py)
# =============================================================================
COUNT_FILE = "traffic_counts.csv"

# TC-7 = the 2012 manual count station on Peace Avenue (Monday 30 April 2012).
# "WE" = West->East (eastbound), "EW" = East->West (westbound).
TC7_HOURLY_IDS = P(
    {"WE": {7: "TC01114", 8: "TC01117", 9: "TC01120"},
     "EW": {7: "TC01115", 8: "TC01118", 9: "TC01121"}},
    "observed: traffic_counts.csv TC01114,TC01115,TC01117,TC01118,TC01120,TC01121 "
    "(TC-7 Peace Ave, Mon 30 Apr 2012, jica_counts_annex.pdf p285, confidence high)",
    "Hourly vehicles per direction, all 14 classes together.")

# 16-hour (06:00-22:00) totals by vehicle class at TC-7, same Monday.
# We group the 14 classes into the 5 vehicle types the model uses.
# The split by class is NOT published per hour, so the same 16-hour share is
# applied to every hour (this is stated as an assumption below).
TC7_CLASS_IDS = P(
    {"WE": {"car":         ["TC01159", "TC01169", "TC01170", "TC01171", "TC01172"],
            "minibus":     ["TC01160", "TC01161"],
            "bus":         ["TC01162"],
            "light_truck": ["TC01163"],
            "heavy_truck": ["TC01164", "TC01165", "TC01166", "TC01167", "TC01168"],
            "total":       ["TC01173"]},
     "EW": {"car":         ["TC01174", "TC01184", "TC01185", "TC01186", "TC01187"],
            "minibus":     ["TC01175", "TC01176"],
            "bus":         ["TC01177"],
            "light_truck": ["TC01178"],
            "heavy_truck": ["TC01179", "TC01180", "TC01181", "TC01182", "TC01183"],
            "total":       ["TC01188"]}},
    "observed: traffic_counts.csv TC01159-TC01188 (TC-7 16-hour class totals, "
    "jica_counts_annex.pdf p282 (W-E) and p284 (E-W), confidence high)",
    "car = cars+motorbikes+bicycles+animal carts+others (together <0.2% are not cars); "
    "minibus = micro bus + small bus; bus = large bus; light truck = rigid <3.5 t; "
    "heavy truck = all bigger trucks and tractors.")
CLASS_SPLIT_SAME_EVERY_HOUR = P(
    True, "ASSUMPTION",
    "The hourly split by vehicle class was not extracted from the report (15-minute class "
    "sheets, annex p276-284), so the 16-hour share is used for each hour.")

# IS-3 = Peace Avenue x Narni Street, hourly turning counts, Monday 30 Apr 2012.
# Movement codes (our reading of the diagram, confidence MEDIUM):
#   approach 1 = from the east (westbound Peace Ave), 2 = from the north,
#   3 = from the west (eastbound Peace Ave), 4 = from the south;
#   -1 right turn, -2 straight, -3 left turn, -4 U-turn.
IS3_FIRST_ID = P(
    {7: "TC01865", 8: "TC01880", 9: "TC01895"},
    "observed: traffic_counts.csv TC01865-TC01908 (IS-3 Peace Ave x Narni St, "
    "Mon 30 Apr 2012, jica_counts_annex.pdf p176; movement meaning confidence medium)",
    "Id of movement 1-1 for each hour; the 14 movements follow in order "
    "(1-1,1-2,1-3,1-4,2-1,2-2,2-3,3-1,3-2,3-3,3-4,4-1,4-2,4-3).")
IS3_SHARES_AT_ALL_JUNCTIONS = P(
    True, "ASSUMPTION",
    "Only one Peace Ave junction (IS-3) has published turning counts, so its turning "
    "PROPORTIONS are used at every model junction. Narni St is a major road; at smaller "
    "real junctions fewer vehicles turn, so this probably overstates turning.")
UTURNS_TREATED_AS_THROUGH = P(
    True, "ASSUMPTION",
    "U-turns (movements 1-4 and 3-4, 1-3% of the main-road approach) are counted as "
    "'stays on Peace Avenue'; the model has no U-turn slots.")
FLOW_BALANCE_RULE = P(
    "constant main-road flow", "ASSUMPTION",
    "At every junction the number of vehicles joining Peace Ave from side streets is set "
    "EQUAL to the number leaving it, so the main-road flow is the same on every block and "
    "equals the TC-7 count (checked with GEH at the virtual TC-7 detector). At IS-3 the "
    "two differ (08-09 eastbound: 958 leave, 665 join; westbound: 243 leave, 701 join); "
    "per direction we use the SMALLER one, so no modelled turning movement is larger than "
    "the one counted at the busy Narni St junction. Directions of turning (right/left, "
    "north/south) keep the IS-3 proportions. A first try with 'joining = observed leaving' "
    "overloaded the north side street (728 left turns/h vs 535 counted) and the model "
    "could not carry the counted flow.")

# Observed 2012 floating-car travel times, Peace Ave segment Narni St <-> Sapporo.
# Only the MORNING runs are used (our model is a morning model).
SPEED_FILE = "travel_speeds.csv"
CALIBRATION_TARGET_IDS = P(
    {"WE": ["TS00156"],                 # Sapporo -> Narni, eastbound, 1.21 km, run M-Second
     "EW": ["TS00151", "TS00152"]},     # Narni -> Sapporo, westbound, 1.27 km, runs M-First, M-Third
    "observed: travel_speeds.csv TS00151,TS00152,TS00156 (2012 travel-time survey, "
    "jica_counts_annex.pdf p191-192, confidence MEDIUM)",
    "Values are in decimal hours rounded to 0.01 h (36 s). Morning survey period was "
    "09:00-11:00. Only 1 eastbound and 2 westbound runs exist.")
CALIBRATION_SEGMENT_KM = P(
    {"WE": 1.21, "EW": 1.27},
    "observed: travel_speeds.csv TS00156 (1.21 km) and TS00151/TS00152 (1.27 km)",
    "Segment lengths printed in the survey, used to turn hours into km/h.")
CONTEXT_SPEED_IDS = P(
    ["TS00056", "TS00058"],
    "observed: travel_speeds.csv TS00056,TS00058 (Peace Ave car speeds 2007, masterplan p19)",
    "Shown for comparison only (different year, time of day not stated); not calibrated to.")

# =============================================================================
# 3. SYNTHETIC ROAD GEOMETRY (ALL ASSUMPTIONS - real map not available)
# =============================================================================
N_JUNCTIONS = P(7, "ASSUMPTION",
                "Seven signalised junctions: enough for a 1.24 km calibration segment in the "
                "middle with traffic arriving from upstream junctions on both sides.")
BLOCK_LENGTH_M = P(620.0, "ASSUMPTION",
                   "Distance between junctions. Two blocks = 1.24 km, the average length "
                   "of the surveyed Narni-Sapporo segment (1.21 / 1.27 km).")
END_LINK_M = P(400.0, "ASSUMPTION",
               "Road length before the first and after the last junction.")
SIDE_STREET_M = P(300.0, "ASSUMPTION", "Length of each side-street stub.")
MAIN_LANES = P(3, "observed (interpreted): peace_avenue_geometry.csv PG00002, PG00003",
               "Source says '6 lanes'; 3 per direction is our reading (not stated).")
SIDE_LANES = P(2, "ASSUMPTION", "Lanes per direction on side streets.")
SPEED_LIMIT_KMH = P(50, "ASSUMPTION", "Urban speed limit; not in the data.")
CAL_SEGMENT_JUNCTIONS = P(
    (3, 5), "ASSUMPTION",
    "Model junction J3 stands in for Sapporo (west end) and J5 for Narni St (east end). "
    "Travel time is measured stop line to stop line, so delay at J4 and J5 is included "
    "(eastbound) or at J4 and J3 (westbound).")
TC7_DETECTOR_BLOCK = P((4, 5), "ASSUMPTION",
                       "Virtual TC-7 count detector placed mid-block between J4 and J5.")
BUS_LANE_GAP_BEFORE_JUNCTION_M = P(
    80.0, "ASSUMPTION (based on peace_avenue_geometry.csv PG00014)",
    "PG00014 says right-turning cars may enter the bus priority lane. We open the kerb "
    "lane to all vehicles in the last 80 m before each junction so cars can turn right.")

# =============================================================================
# 4. SIGNALS
# =============================================================================
YELLOW_S = P(3, "ASSUMPTION", "Amber time per phase change (common practice).")
ALL_RED_S = P(2, "ASSUMPTION", "All-red clearance per phase change (common practice).")
BASELINE_OFFSETS = P(
    "uncoordinated (fixed pseudo-random offsets, seed 2012)",
    "derived: signals_and_policy.csv SP00098 (2007: isolated fixed-time, no coordination)",
    "2012 signal plans are not published; 2007 signals were isolated fixed-time, so "
    "the baseline has no green wave. Offsets are drawn once at random and never changed.")
PROTECTED_LEFT_S = P(
    6, "ASSUMPTION (netconvert's default left-turn phase length)",
    "After Peace Ave green, the left-turn pockets get 6 s of protected green. Without it, "
    "left-turners found no gaps in ~2,400 veh/h of oncoming traffic, the pockets overflowed "
    "and blocked a through lane. IS-3 did carry 80 left turns/h westbound, so real "
    "left-turners do get through somehow. Real phase plans are not in the data.")
LEFT_TURN_POCKETS = P(
    True, "ASSUMPTION (mixed evidence: peace_avenue_geometry.csv PG00005 shows dedicated "
    "left lanes at the Post Office junction; PG00006 an arterial junction without one)",
    "Every Peace Ave approach has an 80 m left-turn-only pocket next to its 3 lanes; every "
    "side-street approach has lane 0 = right + straight, lane 1 = left only.")
RIGHT_TURN_ON_RED = P(
    True, "ASSUMPTION (inferred from traffic_counts.csv TC01887: 916 right turns/h at IS-3)",
    "IS-3 carried 916 eastbound right turns in 08-09. One kerb lane cannot carry that on "
    "Peace Ave green alone, so the real junction must let right-turners go at other times "
    "(slip lane or turn on red). Model: right turns may go on red after stopping and "
    "giving way. Real rule/layout not in the data.")
SATURATION_FLOW_PCU_H = P(
    2000, "observed (as an assumption in the source): signals_and_policy.csv SP00083",
    "JICA's assumed saturation flow per lane; used only to compute the demand-matched "
    "green split in scenario D.")
CYCLE_REFERENCE_S = P(
    120, "observed: signals_and_policy.csv SP00088 (one unnamed example plan, 2021)",
    "The only published cycle length; the calibration searches around it.")

# =============================================================================
# 5. VEHICLES AND DRIVERS (SUMO defaults unless calibrated)
# =============================================================================
VEHICLE_TYPES = P(
    {  # length (m), max speed (m/s), accel, decel, SUMO vehicle class
        "car":         dict(length=4.5,  accel=2.6, decel=4.5, vClass="passenger"),
        "minibus":     dict(length=6.5,  accel=2.0, decel=4.0, vClass="passenger"),
        "bus":         dict(length=12.0, accel=1.2, decel=4.0, vClass="bus"),
        "light_truck": dict(length=6.0,  accel=2.0, decel=4.0, vClass="delivery"),
        "heavy_truck": dict(length=12.0, accel=1.0, decel=4.0, vClass="truck"),
    },
    "ASSUMPTION", "Typical sizes; SUMO default driving behaviour otherwise.")
MINIBUS_USES_BUS_LANE = P(
    False, "ASSUMPTION",
    "Micro/small buses (5.6% of eastbound traffic) are treated as general traffic: no "
    "data on whether they may use the lane or where they stop.")
DRIVER_SIGMA = P(0.5, "ASSUMPTION", "SUMO default driver imperfection.")

# =============================================================================
# 6. BUSES (large buses only run as scheduled lines with stops)
# =============================================================================
BUS_DWELL_S = P(20, "ASSUMPTION", "Seconds a bus stands at each stop (no data).")
BUS_STOP_LENGTH_M = P(45.0, "ASSUMPTION", "Room for about 3 buses at once.")
BUS_STOP_POSITION_M = P(200.0, "ASSUMPTION",
                        "One stop per direction per block, starting 200 m after the junction.")
BUSES_RUN_FULL_CORRIDOR = P(True, "ASSUMPTION",
                            "Large buses enter at one end and leave at the other (no bus-route data).")

# =============================================================================
# 7. CALIBRATION (scripts/calibrate.py) - grid of physically meaningful knobs
# =============================================================================
CALIB_GRID = P(
    {"main_green_share": [0.55, 0.60, 0.65, 0.70],
     "cycle_s": [100, 120, 140],
     "tau_s": [1.0, 1.3]},
    "ASSUMPTION (search ranges)",
    "main_green_share = share of the usable cycle given to Peace Avenue; cycle around the "
    "published 120 s example; tau = drivers' desired time gap (SUMO default 1.0 s; "
    "1.3 s means more cautious drivers and lower capacity). Exploratory runs during model building showed shares below 0.55 cannot carry the eastbound count, so the grid starts at 0.55 to keep the runtime reasonable.")
CALIB_SEEDS = P([101, 102], "ASSUMPTION",
                "Two fixed random seeds, different from the scenario seeds 1-5.")
CALIB_WINDOW = P((9 * 3600, 10 * 3600), "derived: survey morning period 09:00-11:00 (TS00151 notes)",
                 "Simulated cars that ENTER the segment 09:00-10:00 are compared with the "
                 "morning runs (our demand stops at 10:00, so 10:00-11:00 is not simulated).")
GEH_LIMIT = P(5.0, "ASSUMPTION (standard practice, UK DMRB)",
              "Simulated hourly flow should be within GEH 5 of the count.")

# =============================================================================
# 8. SCENARIOS
# =============================================================================
SCENARIO_SEEDS = P([1, 2, 3, 4, 5], "ASSUMPTION", "Five random seeds per scenario.")
SCENARIOS = P(
    {"A_baseline":   "Calibrated 2012 baseline: no bus lane, uncoordinated fixed-time signals",
     "B_buslane":    "Kerb lane bus-only (fully respected), opened to all in the last 80 m",
     "C_buslane_tsp": "B + transit signal priority (green extension / early green for buses)",
     "D_retiming":   "No bus lane; green split matched to demand + eastbound green wave",
     "E_buslane_violation": "B, but a share of cars ignores the bus lane"},
    "ASSUMPTION", "")
BASELINE_HAS_BUS_LANE = P(
    False, "derived: public_transport.csv PT00007 and peace_avenue_geometry.csv PG00014 "
    "describe the bus priority lane in 2021; no source says it existed in April 2012",
    "So the 2012 baseline has no bus lane.")
TSP_DETECT_DISTANCE_M = P(120.0, "ASSUMPTION", "A bus within 120 m of the stop line asks for priority.")
TSP_MAX_EXTENSION_S = P(15, "ASSUMPTION", "Peace Ave green may be held up to 15 s longer per cycle.")
TSP_MIN_SIDE_GREEN_S = P(20, "ASSUMPTION", "Side street always keeps at least 20 s of green (of about 40 s normally), so priority cannot starve the side streets.")
GREEN_WAVE_SPEED_KMH = P(35, "ASSUMPTION", "Progression speed for scenario D offsets.")
VIOLATION_SHARE = P(
    0.20, "ASSUMPTION (motivated by public_transport.csv PT00017: 465,799 bus-lane "
    "violations enforced in 2019)",
    "The data give a count of fines, not the share of cars that violate; 20% is a guess.")

# =============================================================================
# 9. PERSON DELAY (vehicle occupancy was NEVER surveyed - all assumptions)
# =============================================================================
CAR_OCCUPANCY = P(1.5, "ASSUMPTION", "People per car (also used for trucks: 1.0, see below).")
CAR_OCCUPANCY_RANGE = P([1.2, 1.5, 2.0], "ASSUMPTION", "Sensitivity range for the break-even table.")
TRUCK_OCCUPANCY = P(1.0, "ASSUMPTION", "Driver only.")
MINIBUS_OCCUPANCY = P(
    10, "ASSUMPTION (context: public_transport.csv PT00044/PT00046, 2007: 151 passengers "
    "per minibus per day / 16 trips = about 9 boardings per trip)",
    "Boardings per trip are not on-board occupancy; used only as an order of magnitude.")
BUS_OCCUPANCY_RANGE = P(
    [10, 20, 40, 60, 80, 100], "ASSUMPTION (context: public_transport.csv PT00036/PT00038, "
    "2007: 357 fare-paying passengers per large bus per day / 15 trips = about 24 "
    "boardings per trip; PT00025 vs PT00026 suggest true ridership about 2.5x fare-paying)",
    "Person delay is reported for each of these bus loads instead of one guess.")
