"""
Step 2: create the traffic demand (who drives where, and how many per hour).

EVERY NUMBER IN THIS FILE IS AN ASSUMPTION. They are rough guesses loosely
inspired by the JICA Ulaanbaatar study (2007-2010: private cars ~28-30% of
trips, buses carry a large share of people, car speeds on main roads 25-30 km/h).
They must be replaced with real counts from the UB traffic control centre
before any conclusion is drawn about the real Peace Avenue.

Writes:
  demand/routes.rou.xml   - car flows + bus lines (1 simulated hour of departures)
  demand/busstops.add.xml - bus stop locations
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DEM = os.path.join(HERE, "..", "demand")
os.makedirs(DEM, exist_ok=True)

N = 14
DEMAND_SECONDS = 3600          # departures happen during 1 hour (e.g. 07:30-08:30)

# ---------------- ASSUMPTIONS (replace with real counts) ----------------
THROUGH_EB = 1100   # cars/hour driving the whole corridor west -> east
THROUGH_WB = 1300   # cars/hour driving the whole corridor east -> west (toward centre)
SIDE_TO_EAST = 30   # cars/hour from EACH side street that turn and go to the east end
SIDE_TO_WEST = 30   # cars/hour from EACH side street that turn and go to the west end
SIDE_ACROSS = 20    # cars/hour from EACH side street that cross straight over
END_TO_SIDE = 10    # cars/hour from EACH corridor end that leave at EACH side street
BUS_HEADWAY = 90    # one bus every 90 seconds in each direction (40 buses/hour/direction)
BUS_DWELL = 20      # seconds a bus stands at each stop
# -------------------------------------------------------------------------

chain = ["W"] + [f"J{i}" for i in range(1, N + 1)] + ["E"]
eb_edges = [f"{a}_{b}" for a, b in zip(chain[:-1], chain[1:])]
wb_edges = [f"{b}_{a}" for a, b in zip(chain[:-1], chain[1:])][::-1]

# Bus stops on every second block (7 per direction), in the right-hand lane.
eb_stops = [eb_edges[i] for i in range(2, len(eb_edges) - 1, 2)]
wb_stops = [wb_edges[i] for i in range(2, len(wb_edges) - 1, 2)]

stops = ['<additional>']
for e in eb_stops + wb_stops:
    stops.append(f'  <busStop id="stop_{e}" lane="{e}_0" startPos="200" endPos="240"/>')
stops.append('</additional>')
with open(os.path.join(DEM, "busstops.add.xml"), "w") as f:
    f.write("\n".join(stops) + "\n")

def p(vph):
    # probability of a departure in each second -> random (Poisson-like) arrivals,
    # so different random seeds give slightly different traffic, like real days.
    return f"{vph / 3600:.5f}"

r = ['<routes>',
     '  <vType id="car" vClass="passenger" length="4.5" maxSpeed="16.7" sigma="0.5"/>',
     '  <vType id="bus" vClass="bus" length="12" maxSpeed="16.7" accel="1.2" decel="4" sigma="0.3"/>']

flows = []
flows.append(("thru_EB", "W_J1", "J14_E", THROUGH_EB))
flows.append(("thru_WB", "E_J14", "J1_W", THROUGH_WB))
for i in range(1, N + 1):
    for s in ("N", "S"):
        other = "S" if s == "N" else "N"
        src = f"{s}{i}_J{i}"
        flows.append((f"{s}{i}_toE", src, "J14_E", SIDE_TO_EAST))
        flows.append((f"{s}{i}_toW", src, "J1_W", SIDE_TO_WEST))
        flows.append((f"{s}{i}_across", src, f"J{i}_{other}{i}", SIDE_ACROSS))
        flows.append((f"W_to_{s}{i}", "W_J1", f"J{i}_{s}{i}", END_TO_SIDE))
        flows.append((f"E_to_{s}{i}", "E_J14", f"J{i}_{s}{i}", END_TO_SIDE))
for fid, a, b, vph in flows:
    r.append(f'  <flow id="{fid}" type="car" begin="0" end="{DEMAND_SECONDS}" '
             f'from="{a}" to="{b}" probability="{p(vph)}" departLane="best" departSpeed="max"/>')

for name, edges, stl in (("bus_EB", eb_edges, eb_stops), ("bus_WB", wb_edges, wb_stops)):
    r.append(f'  <flow id="{name}" type="bus" begin="0" end="{DEMAND_SECONDS}" '
             f'period="{BUS_HEADWAY}" departLane="0" departSpeed="max">')
    r.append(f'    <route edges="{" ".join(edges)}"/>')
    for e in stl:
        r.append(f'    <stop busStop="stop_{e}" duration="{BUS_DWELL}"/>')
    r.append('  </flow>')
r.append('</routes>')
with open(os.path.join(DEM, "routes.rou.xml"), "w") as f:
    f.write("\n".join(r) + "\n")

car_vph = sum(v for *_, v in flows)
print(f"Expected cars per hour (all flows): {car_vph}")
print(f"Buses per hour: {2 * DEMAND_SECONDS // BUS_HEADWAY}")
