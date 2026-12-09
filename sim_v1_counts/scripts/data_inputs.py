"""
data_inputs.py - read the real 2012 numbers from ../data/*.csv BY CODE.

Nothing in here is typed in by hand. config.py says WHICH rows (record ids) to
use; this file opens the CSV files, finds those rows, checks that each row is
really what we think it is (right station, right date, right hour, right
direction), and turns them into the numbers the model needs:

  hourly_counts()     vehicles per hour per direction at TC-7, 07:00-10:00
  class_shares()      share of cars / minibuses / buses / trucks per direction
  turning_shares()    IS-3 turning proportions per hour (leave / enter / cross)
  calibration_targets() observed 2012 morning travel speeds per direction

If someone edits a CSV or a record id, the checks below stop the program with
a clear message instead of silently using a wrong number.

Run it on its own to print every number used:   python3 scripts/data_inputs.py
It also writes inputs_used.csv (one line per data value used, with its id).
"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.abspath(os.path.join(ROOT, "..", "data"))
sys.path.insert(0, ROOT)
import config as C  # noqa: E402  (the parameter file one folder up)

# Every value we read is also remembered here, so we can write inputs_used.csv
USED = []


def _load(filename):
    """Read a whole CSV file into a dictionary: record_id -> row."""
    with open(os.path.join(DATA, filename), newline="", encoding="utf-8") as fh:
        return {row["record_id"]: row for row in csv.DictReader(fh)}


_CACHE = {}


def record(filename, rid, must_contain=None, purpose=""):
    """Return one row of a data file, after checking it.

    must_contain: {column: text} - each text must appear in that column,
                  otherwise we stop with an error (protects against wrong ids).
    """
    if filename not in _CACHE:
        _CACHE[filename] = _load(filename)
    rows = _CACHE[filename]
    if rid not in rows:
        raise SystemExit(f"Record {rid} not found in data/{filename}")
    row = rows[rid]
    for col, text in (must_contain or {}).items():
        if text not in row[col]:
            raise SystemExit(f"Record {rid} in {filename}: column '{col}' is "
                             f"'{row[col]}', expected it to contain '{text}'")
    USED.append({"file": filename, "record_id": rid, "value": row["value"],
                 "unit": row["unit"], "survey_year": row["survey_year"],
                 "confidence": row["confidence"], "used_for": purpose,
                 "description": row["description"]})
    return row


def _hour_label(h):
    """The CSV writes hours like '8:00-9:00'."""
    return f"{h}:00-{h + 1}:00"


# -----------------------------------------------------------------------------
def hourly_counts():
    """TC-7 vehicles per hour: {'WE': {7: 1762, 8: 2622, 9: 2432}, 'EW': {...}}."""
    ids = C.TC7_HOURLY_IDS["value"]
    names = {"WE": "West-East", "EW": "East-West"}
    out = {}
    for d, per_hour in ids.items():
        out[d] = {}
        for h, rid in per_hour.items():
            row = record(C.COUNT_FILE, rid,
                         {"location": "TC-7", "survey_date": "2012-04-30",
                          "direction": names[d], "time_period": _hour_label(h),
                          "metric": "hourly traffic volume"},
                         purpose=f"hourly demand {d} {h}:00")
            out[d][h] = int(row["value"])
    return out


def class_shares():
    """Share of each model vehicle type in the 16-hour TC-7 count, per direction."""
    ids = C.TC7_CLASS_IDS["value"]
    names = {"WE": "West-East", "EW": "East-West"}
    out = {}
    for d, groups in ids.items():
        counts = {}
        for group, rids in groups.items():
            total = 0
            for rid in rids:
                row = record(C.COUNT_FILE, rid,
                             {"location": "TC-7", "survey_date": "2012-04-30",
                              "direction": names[d], "time_period": "16-hour"},
                             purpose=f"vehicle mix {d}: {group}")
                total += int(row["value"])
            counts[group] = total
        grand = counts.pop("total")
        # check: our five groups must add up exactly to the printed TOTAL
        if sum(counts.values()) != grand:
            raise SystemExit(f"Class groups for {d} add to {sum(counts.values())}, "
                             f"printed TOTAL is {grand}")
        out[d] = {g: v / grand for g, v in counts.items()}
        out[d]["_counts"] = counts
        out[d]["_total"] = grand
    return out


# Order of the 14 IS-3 movements in the CSV (one hour block)
IS3_CODES = ["1-1", "1-2", "1-3", "1-4", "2-1", "2-2", "2-3",
             "3-1", "3-2", "3-3", "3-4", "4-1", "4-2", "4-3"]


def is3_movements(hour):
    """Raw IS-3 movement volumes for one hour: {'1-1': 163, ...}."""
    first = C.IS3_FIRST_ID["value"][hour]
    num = int(first[2:])
    out = {}
    for k, code in enumerate(IS3_CODES):
        rid = f"TC{num + k:05d}"
        row = record(C.COUNT_FILE, rid,
                     {"location": "IS-3", "survey_date": "2012-04-30",
                      "direction": f"movement {code}:", "time_period": _hour_label(hour)},
                     purpose=f"IS-3 turning share, {hour}:00, movement {code}")
        out[code] = int(row["value"])
    return out


def turning_shares(hour):
    """Turn the IS-3 movement counts for one hour into proportions the model uses.

    For each Peace Avenue direction:
      leave_right  share of main-road vehicles that turn right into a side street
      leave_left   share that turn left into a side street
                   (both scaled so that leaving = joining, see the balancing rule)
      (U-turns are counted as staying on Peace Avenue - see config)
      enter_from_N share of the side-street vehicles joining this direction that
                   come from the north side street (the rest come from the south)
    For the side streets:
      cross_ratio  vehicles crossing straight over Peace Ave, per vehicle that
                   turns onto Peace Ave (at IS-3)
      cross_from_N share of those crossing vehicles that come from the north
    """
    m = is3_movements(hour)
    out = {}
    # (approach, right-turn code, left-turn code, joins from north, joins from south)
    spec = {"WE": ("3", "3-1", "3-3", "2-3", "4-1"),   # eastbound: approach 3 (from the west)
            "EW": ("1", "1-1", "1-3", "2-1", "4-3")}   # westbound: approach 1 (from the east)
    for d, (a, r_code, l_code, jn, js) in spec.items():
        approach = sum(m[f"{a}-{k}"] for k in (1, 2, 3, 4))
        leave = m[r_code] + m[l_code]          # vehicles turning OFF Peace Ave
        join = m[jn] + m[js]                    # vehicles turning ONTO Peace Ave
        # BALANCING RULE (see config.FLOW_BALANCE_RULE): the model needs
        # "joining = leaving" at every junction so the main-road flow stays equal
        # to the TC-7 count. We use the SMALLER of the two observed numbers, so no
        # modelled movement is bigger than what was counted at IS-3.
        balance = min(leave, join)
        out[d] = {
            # share of main-road vehicles that turn off, right / left
            "leave_right": balance / approach * m[r_code] / leave,
            "leave_left": balance / approach * m[l_code] / leave,
            # of the vehicles joining, the share coming from the north side street
            "enter_from_N": m[jn] / join,
            "IS3_approach": approach, "IS3_leave": leave, "IS3_join": join,
            "balance_volume": balance,
        }
    turn_onto_main = sum(out[d]["IS3_join"] for d in spec)
    cross = m["2-2"] + m["4-2"]
    # Side-street vehicles crossing Peace Ave straight over, per vehicle turning onto it
    out["cross_ratio"] = cross / turn_onto_main
    out["cross_from_N"] = m["2-2"] / cross
    out["_raw"] = m
    return out


def calibration_targets():
    """Observed 2012 morning speeds (km/h) on the Narni-Sapporo segment, per direction."""
    ids = C.CALIBRATION_TARGET_IDS["value"]
    km = C.CALIBRATION_SEGMENT_KM["value"]
    check = {"WE": "eastbound", "EW": "westbound"}
    out = {}
    for d, rids in ids.items():
        hours = []
        for rid in rids:
            row = record(C.SPEED_FILE, rid,
                         {"direction": check[d], "time_period": "morning",
                          "location": f"({km[d]:.2f} km)", "survey_year": "2012"},
                         purpose=f"calibration target {d}")
            hours.append(float(row["value"]))
        speeds = [km[d] / h for h in hours]
        # The source rounds to 0.01 h, so the true time is within +-0.005 h
        lo = [km[d] / (h + 0.005) for h in hours]
        hi = [km[d] / (h - 0.005) for h in hours]
        out[d] = {"hours": hours, "km": km[d],
                  "speed_kmh": km[d] / (sum(hours) / len(hours)),   # length / mean time
                  "speed_runs_kmh": speeds,
                  "rounding_range_kmh": (min(lo), max(hi)), "n_runs": len(hours)}
    return out


def context_speeds():
    """2007 Peace Ave car speeds, for comparison only."""
    out = {}
    for rid in C.CONTEXT_SPEED_IDS["value"]:
        row = record(C.SPEED_FILE, rid, {"location": "Peace Avenue", "survey_year": "2007"},
                     purpose="context only (2007 speed)")
        out["WE" if row["direction"] == "East" else "EW"] = float(row["value"])
    return out


def write_inputs_used(path):
    """Write every data value the model used, with its record id."""
    seen, rows = set(), []
    for u in USED:
        key = (u["record_id"], u["used_for"])
        if key not in seen:
            seen.add(key)
            rows.append(u)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    print("TC-7 hourly counts:", hourly_counts())
    cs = class_shares()
    for d in cs:
        print(d, {k: (round(v, 4) if not k.startswith("_") else v) for k, v in cs[d].items()})
    for h in C.DEMAND_HOURS["value"]:
        t = turning_shares(h)
        print(h, {k: v for k, v in t.items() if k != "_raw"})
    print("Calibration targets:", calibration_targets())
    print("2007 context:", context_speeds())
    write_inputs_used(os.path.join(ROOT, "inputs_used.csv"))
    print("Wrote inputs_used.csv with", len(USED), "rows")
