"""Build tidy CSVs of Ulaanbaatar / Peace Avenue traffic facts from four PDFs.

Run: python3 -I build.py
Annex count tables are parsed from pdftotext output; all other facts were read
by a person from the cited page and typed in below (see `confidence`).
"""
import csv
import os
import re
import sys

sys.path.insert(0, "/tmp/claude-0/s/745594638849/scratchpad/work")
import parse_annex as pa  # noqa: E402

OUT = "/home/user/City-traffic/data"
os.makedirs(OUT, exist_ok=True)

COLS = ["record_id", "metric", "location", "direction", "time_period",
        "vehicle_class", "value", "unit", "description", "data_type",
        "survey_year", "survey_date", "source_file", "source_page",
        "table_or_figure", "confidence", "notes"]

J22 = "jica_2022.pdf"
ANX = "jica_counts_annex.pdf"
MP = "jica_masterplan_summary.pdf"
EA = "easts_2013.pdf"

tables = {k: [] for k in ["traffic_counts", "travel_speeds", "public_transport",
                          "mode_share_and_trips", "vehicles_and_population",
                          "signals_and_policy", "peace_avenue_geometry"]}
PREFIX = {"traffic_counts": "TC", "travel_speeds": "TS", "public_transport": "PT",
          "mode_share_and_trips": "MS", "vehicles_and_population": "VP",
          "signals_and_policy": "SP", "peace_avenue_geometry": "PG"}


def add(tab, **kw):
    row = {c: "" for c in COLS}
    for k, v in kw.items():
        assert k in COLS, k
        row[k] = v
    tables[tab].append(row)


def an_label(n):
    labs = re.findall(r"AN-\d+", pa.page(n))
    return labs[-1] if labs else ""


# ---------------------------------------------------------------------------
# 1. 2012 Ajilchin annex: TC hourly summaries, sheet class totals, IS-3 movements
# ---------------------------------------------------------------------------
summ = pa.summary_pages()
sheets = pa.sheet_totals()
used_sheets = set()
problems = []

for s in summ:
    st = s["station"]
    loc = pa.STATIONS[st]
    date = pa.date_from_label(st, s["date_label"])
    day = pa.DAYTYPE.get(date[:10], "")
    dnote = f"{date[:10]} was a {day} (calendar). " if day else ""
    hrs = pa.HOURS[st]
    tab = f"Hourly traffic volume summary table for {st}, chart title '{st} /{s['date_label']}/' (printed page {an_label(s['page'])})"
    sums = [0, 0]
    for (h, a, b, t) in s["rows"]:
        a, b, t = int(a), int(b), int(t)
        if a + b != t:
            problems.append(f"{st} p{s['page']} {h}: {a}+{b}!={t}")
        sums[0] += a
        sums[1] += b
        for d, v in ((s["dirs"][0], a), (s["dirs"][1], b), ("both directions (printed TOTAL column)", t)):
            add("traffic_counts", metric="hourly traffic volume", location=loc,
                direction=d, time_period=f"{h.replace('~', ':00-')}:00",
                vehicle_class="all classes (14-class manual count)", value=v,
                unit="vehicles/hour",
                description=f"Manual classified count, {st}, hour {h}, {d}",
                data_type="observed", survey_year=2012, survey_date=date,
                source_file=ANX, source_page=s["page"], table_or_figure=tab,
                confidence="high",
                notes=dnote + f"Station counted {hrs} h per day. Hour label '{h}' as printed.")
    # direction totals (sum of hourly rows) and match to data-sheet TOTAL rows
    for i, d in enumerate(s["dirs"]):
        match = [k for k, sh in enumerate(sheets)
                 if sh["station"] == st and sh["vals"][15] == sums[i] and k not in used_sheets]
        if len(match) != 1:
            problems.append(f"{st} {date} {d}: sum {sums[i]} matched {len(match)} sheets")
            continue
        k = match[0]
        used_sheets.add(k)
        sh = sheets[k]
        if sum(sh["vals"][:14]) != sh["vals"][14]:
            problems.append(f"sheet p{sh['page']} classes do not sum")
        per = f"{hrs}-hour total (06:00-22:00)" if hrs == 16 else "24-hour total (06:00-06:00 next day)"
        for ci, cname in enumerate(pa.CLASSES + ["TOTAL (all classes)"]):
            v = sh["vals"][ci] if ci < 14 else sh["vals"][15]
            add("traffic_counts", metric="daily traffic volume by vehicle class",
                location=loc, direction=d, time_period=per, vehicle_class=cname,
                value=v, unit="vehicles/period",
                description=f"{per} count of {cname}, {st}, {d}",
                data_type="observed", survey_year=2012, survey_date=date,
                source_file=ANX, source_page=sh["page"],
                table_or_figure=f"Traffic Count Data Sheet {st}, 'НИЙТ/TOTAL' row (printed page {an_label(sh['page'])})",
                confidence="high",
                notes=dnote + f"Direction/date assigned because this sheet's TOTAL ({sh['vals'][15]}) equals the sum of the {d} hourly column on page {s['page']}.")

# IS summaries
IS3_MOVES = {
    "1": ("approach from EAST (westbound Peace Avenue)", {"1": "right turn to north", "2": "through, westbound on Peace Avenue", "3": "left turn to south", "4": "U-turn"}),
    "2": ("approach from NORTH (southbound cross street)", {"1": "right turn to west", "2": "through, southbound", "3": "left turn to east"}),
    "3": ("approach from WEST (eastbound Peace Avenue)", {"1": "right turn to south", "2": "through, eastbound on Peace Avenue", "3": "left turn to north", "4": "U-turn"}),
    "4": ("approach from SOUTH (northbound cross street)", {"1": "right turn to east", "2": "through, northbound", "3": "left turn to west"}),
}
is_sum = pa.is_summary_pages()
for s in is_sum:
    st = s["station"]
    lab = s["date_label"] or "04-30-2012"
    date = pa.date_from_label(st, lab.rstrip("/"))
    if s["date_label"] is None:
        date = "2012-04-30"
    day = pa.DAYTYPE.get(date[:10], "")
    loc = pa.STATIONS[st]
    tab = f"Hourly turning-movement summary table {st} /{date}/ (printed page {an_label(s['page'])}); movement codes defined in diagram on page {s['page'] - 1}"
    for (h, vals) in s["rows"]:
        if sum(vals[:-1]) != vals[-1]:
            problems.append(f"{st} p{s['page']} {h} movement sum mismatch")
        if st != "IS-3" and h != "Total":
            continue  # IS-1/IS-2: only the 16-hour totals are kept
        for code, v in list(zip(s["codes"], vals[:-1])) + [("all movements", vals[-1])]:
            if st == "IS-3" and code != "all movements":
                ap, mv = IS3_MOVES[code[0]]
                desc = f"movement {code}: {ap}, {mv[code[2]]}"
                conf = "medium"
                note = ("Value read from text table (exact). Movement meaning (approach side and turn) was interpreted by us from the colour-coded diagram on page 145 "
                        "(north at top, Mongolian labels Баруун=West left, Зүүн=East right); verify before use.")
            else:
                desc = f"movement {code}" if code != "all movements" else "all movements"
                conf = "high" if code == "all movements" or st != "IS-3" else "medium"
                note = "Movement code meaning is shown only in the diagram on the preceding page (not interpreted here)." if code != "all movements" else ""
            per = "16-hour total (06:00-22:00)" if h == "Total" else f"{h.replace('~', ':00-')}:00"
            add("traffic_counts",
                metric="intersection turning movement volume" if h != "Total" else "intersection turning movement 16-hour total",
                location=loc, direction=desc, time_period=per,
                vehicle_class="all classes", value=v,
                unit="vehicles/hour" if h != "Total" else "vehicles/16 h",
                description=f"{st} {desc}, {per}", data_type="observed",
                survey_year=2012, survey_date=date, source_file=ANX,
                source_page=s["page"], table_or_figure=tab, confidence=conf,
                notes=(f"{date} was a {day} (calendar). " if day else "") + note)

# IS-3 class breakdown per movement (match sheet totals to movement totals)
for s in is_sum:
    if s["station"] != "IS-3":
        continue
    date = "2012-04-29" if s["date_label"] and s["date_label"].startswith("04-29") else "2012-04-30"
    tot = dict(zip(s["codes"], [r for r in s["rows"] if r[0] == "Total"][0][1][:-1]))
    for code, v in tot.items():
        match = [k for k, sh in enumerate(sheets) if sh["station"] == "IS-3" and sh["vals"][15] == v and k not in used_sheets
                 and ((date == "2012-04-29" and sh["page"] < 147) or (date == "2012-04-30" and sh["page"] > 147))]
        if len(match) != 1:
            problems.append(f"IS-3 {date} {code} total {v}: {len(match)} sheet matches")
            continue
        k = match[0]
        used_sheets.add(k)
        sh = sheets[k]
        ap, mv = IS3_MOVES[code[0]]
        for ci, cname in enumerate(pa.CLASSES):
            add("traffic_counts", metric="intersection movement 16-hour volume by vehicle class",
                location=pa.STATIONS["IS-3"], direction=f"movement {code}: {ap}, {mv[code[2]]}",
                time_period="16-hour total (06:00-22:00)", vehicle_class=cname,
                value=sh["vals"][ci], unit="vehicles/16 h",
                description=f"IS-3 movement {code}, {cname}, 16 h", data_type="observed",
                survey_year=2012, survey_date=date, source_file=ANX, source_page=sh["page"],
                table_or_figure=f"Traffic Count Data Sheet IS-3, 'НИЙТ/TOTAL' row (printed page {an_label(sh['page'])})",
                confidence="medium",
                notes=f"Class values exact; movement assigned because sheet TOTAL {v} equals movement {code} total on page {s['page']}; movement meaning interpreted from diagram p145.")

# ---------------------------------------------------------------------------
# 2. JICA 2022 traffic volumes (typed from pages)
# ---------------------------------------------------------------------------
def tc(**kw):
    kw.setdefault("source_file", J22)
    add("traffic_counts", **kw)

tc(metric="daily traffic volume (range)", location="Peace Avenue (several count points)", time_period="day",
   vehicle_class="all", value="50067-77094", unit="vehicles/day",
   description="Text: 'Traffic volume on Peace Ave. was observed to go from 50,067 to 77,094 vehicles/day'",
   data_type="observed", survey_year=2019, source_page=106, table_or_figure="Section 3.1.1(3)3) text, based on Figure 3.6",
   confidence="high", notes="Count by JICA 'Capacity Development Project for Air Pollution Control in UB Phase 3'. Figure 3.6 shows 77092 not 77094 (see conflicts).")
tc(metric="daily traffic volume", location="Peace Avenue at Sapporo Intersection (count point marked by arrow)", time_period="day",
   vehicle_class="all", value=76274, unit="vehicles/day", description="Count point label on map, Figure 3.6",
   data_type="observed", survey_year=2019, source_page=107, table_or_figure="Figure 3.6", confidence="medium",
   notes="Read from map image at 220 dpi.")
tc(metric="daily traffic volume", location="Peace Avenue between Sapporo and West Intersection (point on Peace Ave line)", time_period="day",
   vehicle_class="all", value=77092, unit="vehicles/day", description="Count point label on map, Figure 3.6",
   data_type="observed", survey_year=2019, source_page=107, table_or_figure="Figure 3.6", confidence="medium",
   notes="Read from map image; position on Peace Ave judged visually.")
tc(metric="daily traffic volume", location="Peace Avenue at West Intersection (count point marked by arrow)", time_period="day",
   vehicle_class="all", value=60052, unit="vehicles/day", description="Count point label on map, Figure 3.6",
   data_type="observed", survey_year=2019, source_page=107, table_or_figure="Figure 3.6", confidence="medium",
   notes="Read from map image at 220 dpi.")
tc(metric="daily traffic volume", location="Ikh Toiruu (highest in city)", time_period="day", vehicle_class="all", value=">80000",
   unit="vehicles/day", description="Text: Ikh Toiruu Street ... exceeds 80,000 a day", data_type="observed", survey_year=2019,
   source_page=107, table_or_figure="Section 3.1.1(3)3) text", confidence="high")
tc(metric="screenline daily traffic", location="East-west screenline across UB", time_period="day", vehicle_class="all",
   value=230000, unit="vehicles/day", description="Total east-west cross-section traffic", data_type="observed",
   survey_year=2019, source_page=143, table_or_figure="Figure 3.44 / text", confidence="high",
   notes="Text says summer survey; Table 3.11 lists survey dates 17/21 Sep 2020 and 5/7 Dec 2021 (see conflicts).")
tc(metric="screenline daily traffic", location="North-south screenline across UB", time_period="day", vehicle_class="all",
   value=180000, unit="vehicles/day", description="Total north-south cross-section traffic", data_type="observed",
   survey_year=2019, source_page=143, table_or_figure="Figure 3.44 / text", confidence="high")

# Table 3.18 intersection volumes (peak / off-peak)
T318 = [(11, "MIS (Mechanical engineering school) Intersection", 4114, 1.317, 4277, 1.369),
        (19, "Narantuul market Intersection", 4967, 1.271, 5245, 1.342),
        (2, "100 Ail Intersection", 6019, 0.758, 9515, 1.198),
        (14, "Encanto Intersection", 4286, 1.013, 4890, 1.155),
        (21, "Bayanburd rotary Intersection", 6213, 1.076, 6213, 1.076),
        (18, "East Intersection (Zuun 4 zam)", 4890, 0.838, 6030, 1.034),
        (3, "Ulzii center west-north Intersection", 4581, 0.819, 5648, 1.01),
        (9, "West Intersection (Baruun 4 zam)", 5227, 0.909, 5676, 0.987),
        (12, "120 myangat Intersection", 3366, 0.638, 5201, 0.986),
        (4, "Dulguun nuur Intersection", 4473, 0.795, 5515, 0.979),
        (7, "Sapporo Intersection", 6418, 0.97, 6418, 0.97),
        (22, "Sansar rotary Intersection", 5551, 0.961, 5551, 0.961),
        (15, "Central post office Intersection", 5549, 0.918, 5549, 0.918),
        (6, "Urgoo movie theater Intersection", 4718, 0.817, 5292, 0.917),
        (23, "Nisekh rotary Intersection", 3535, 0.683, 4596, 0.888),
        (13, "Mongolian State University of Life Sciences Intersection", 2997, 0.747, 3407, 0.852),
        (8, "25 pharmacy Intersection", 5530, 0.739, 6003, 0.802),
        (20, "Tavan Shar Intersection", 5412, 0.561, 6883, 0.713),
        (5, "Eh nyalhas (Ahui uilchilgee) Intersection", 6800, 0.631, 6927, 0.641),
        (17, "Wrestling palace Intersection", 4101, 0.576, 4314, 0.605)]
for no, name, ov, ofr, pv, pfr in T318:
    for per, v in (("off-peak hour", ov), ("peak hour", pv)):
        tc(metric="intersection inflow traffic volume", location=f"{name} (No.{no})", direction="all approaches",
           time_period=per, vehicle_class="all", value=v,
           unit="vehicles (unit not printed; text says traffic volume during peak / off-peak hours)",
           description=f"Inflow volume used for flow-ratio analysis, {name}, {per}",
           data_type="observed (video count from Traffic Control Center CCTV)", survey_year="2021 (study year; video date not stated)",
           source_page=151, table_or_figure="Table 3.18", confidence="medium",
           notes="Table read directly; medium only because the unit and survey date are not printed. Note 23 appears as 'Nisekh' here but No.23 is 'Chuluun ovoo' in Table 3.16 (No.25 is Nisekh).")
    for per, fr in (("off-peak hour", ofr), ("peak hour", pfr)):
        add("signals_and_policy", metric="intersection flow ratio", location=f"{name} (No.{no})", time_period=per,
            value=fr, unit="ratio (sum of critical phase flow ratios; >0.9 = inadequate)",
            description=f"Flow ratio, {name}, {per}", data_type="calculated by JICA from observed volumes + TCC signal phases",
            survey_year="2021 (study year)", source_file=J22, source_page=151, table_or_figure="Table 3.18", confidence="high")

T321 = [("East Intersection", 88149, 192.4, "F", 69.5, "E", 122.9),
        ("Sapporo Intersection", 94134, 160.9, "F", 58.7, "E", 102.2),
        ("No. 17 Intersection", 59736, 183.4, "F", 132.2, "F", 51.2),
        ("West Intersection", 96427, 149.0, "F", 22.6, "C", 126.4),
        ("Bayanburd Intersection", 80688, 185.3, "F", 34.8, "D", 150.5)]
for name, vol, d0, l0, d1, l1, red in T321:
    tc(metric="intersection inflow traffic volume", location=name, direction="all approaches", time_period="day",
       vehicle_class="all", value=vol, unit="veh/day", description=f"Inflow traffic volume used for HCM LOS analysis, {name}",
       data_type="observed/compiled (Traffic Control Center data)", survey_year="2021 (study year)", source_page=169,
       table_or_figure="Table 3.21", confidence="high")
    add("signals_and_policy", metric="average delay per vehicle, existing", location=name, value=d0, unit="sec",
        description=f"HCM delay before improvement (LOS {l0}), {name}", data_type="calculated (HCM)", survey_year="2021 (study year)",
        source_file=J22, source_page=169, table_or_figure="Table 3.21", confidence="high")
    add("signals_and_policy", metric="level of service, existing", location=name, value=l0, unit="HCM LOS letter (A-F)",
        description=f"HCM LOS before improvement, {name}", data_type="calculated (HCM)", survey_year="2021 (study year)",
        source_file=J22, source_page=169, table_or_figure="Table 3.21", confidence="high")
    add("signals_and_policy", metric="average delay per vehicle after grade separation (forecast)", location=name, value=d1,
        unit="sec", description=f"HCM delay after grade separation (LOS {l1}), {name}", data_type="model estimate",
        survey_year="2021 (study year)", source_file=J22, source_page=169, table_or_figure="Table 3.21", confidence="high")
    add("signals_and_policy", metric="delay reduction from grade separation (forecast)", location=name, value=red,
        unit="sec", description=f"Reduction of delay, {name}", data_type="model estimate",
        survey_year="2021 (study year)", source_file=J22, source_page=169, table_or_figure="Table 3.21", confidence="high")

T414 = [("Chinggis Ave.", "6", "-", "90,100", "-", "99,700", "-"),
        ("Da Hupee Ave.", "-", "4", "-", "26,900", "-", "37,100"),
        ("Peace Ave.", "6", "6", "88,700", "61,300", "107,100", "67400")]
for road, lw, le, w19, e19, w30, e30 in T414:
    for part, lanes, v19, v30 in (("western part of UB", lw, w19, w30), ("eastern part of UB", le, e19, e30)):
        if v19 == "-":
            continue
        tc(metric="screenline daily traffic", location=f"{road} ({part})", direction="both directions",
           time_period="day", vehicle_class="all", value=int(v19.replace(",", "")), unit="Vehicle/Day",
           description=f"East-west movement on {road}, {part}, year 2019; road has {lanes} lanes per table",
           data_type="observed or modelled (table does not say)", survey_year=2019, source_page=202,
           table_or_figure="Table 4.14", confidence="high")
        tc(metric="screenline daily traffic (forecast)", location=f"{road} ({part})", direction="both directions",
           time_period="day", vehicle_class="all", value=int(v30.replace(",", "")), unit="Vehicle/Day",
           description=f"Forecast east-west movement on {road}, {part}, year 2030", data_type="model forecast",
           survey_year=2030, source_page=202, table_or_figure="Table 4.14", confidence="high")
tc(metric="screenline daily traffic", location="All east-west roads, western part of UB", time_period="day", vehicle_class="all",
   value=290000, unit="Vehicle/Day", description="Total E-W movement, west (14 lanes; 20,714 veh/day/lane)",
   data_type="observed or modelled (table does not say)", survey_year=2019, source_page=202, table_or_figure="Table 4.14", confidence="high")
tc(metric="screenline daily traffic", location="All east-west roads, eastern part of UB", time_period="day", vehicle_class="all",
   value=221000, unit="Vehicle/Day", description="Total E-W movement, east (18 lanes; 12,228 veh/day/lane). Text says 210,000.",
   data_type="observed or modelled (table does not say)", survey_year=2019, source_page=202, table_or_figure="Table 4.14", confidence="high",
   notes="Text above table says 210,000 vehicles/day; table total says 221,000 (see conflicts).")
tc(metric="daily traffic volume", location="Peace Bridge (railway crossing)", time_period="day", vehicle_class="all",
   value=66300, unit="Vehicle/day", description="Peace Bridge, 4 lanes, 2019 (2030 forecast 89,200)",
   data_type="observed or modelled (table does not say)", survey_year=2019, source_page=203, table_or_figure="Table 4.16", confidence="high")

FORE = [  # (location, before, after, year, project, page)
    ("Peace Ave. (section affected by Ajilchin Flyover)", 121800, 96100, 2030, "D4 Ajilchin Flyover", 300),
    ("Peace Ave. (section affected by Green Avenue)", 96800, 85600, 2030, "D2 Green Avenue (E-W+N-S)", 298),
    ("Peace Ave. western section", 154700, 137000, 2040, "A1 Tuul River Expressway", 291),
    ("Peace Ave. eastern section", 91300, 82600, 2040, "A1 Tuul River Expressway", 291),
    ("Peace Ave. western section", 97900, 92100, 2040, "A2 Northern Ger Area Road", 293),
    ("Peace Ave. eastern section", 66400, 61300, 2040, "A2 Northern Ger Area Road", 293),
    ("Peace Ave. (section affected by Ard Ayush missing link)", 102599, 87800, 2030, "D3 Ard Ayush missing link", 299),
    ("Peace Ave. (eastern part)", 69700, 56400, 2030, "D5 Narni Road East Extension", 301),
]
for loc, b, a, yr, proj, pg in FORE:
    for lab, v in (("without project", b), ("with project", a)):
        tc(metric="forecast daily traffic (PCU)", location=loc, time_period="day", vehicle_class="all (PCU)", value=v,
           unit="PCU/day", description=f"Demand-model forecast {yr}, {lab}: {proj}", data_type="model forecast",
           survey_year=yr, source_page=pg, table_or_figure=f"Project evaluation sheet ({proj})", confidence="high",
           notes="Model output, NOT a count. Different project sheets give different 'without' values for Peace Ave (sections not defined).")
for loc, v, pg, proj in (("Sapporo Intersection flyover (E-W, Peace Ave)", 82200, 303, "E2"),
                         ("Sapporo Intersection (N-S)", 54200, 303, "E2"),
                         ("West Cross Intersection flyover (N-S)", 51300, 305, "E4"),
                         ("West Cross Intersection (E-W, Peace Ave)", 62100, 305, "E4"),
                         ("East Side Intersection flyover (E-W, Peace Ave)", 44700, 302, "E1"),
                         ("East Side Intersection (N-S)", 66100, 302, "E1")):
    tc(metric="forecast daily traffic (PCU)", location=loc, time_period="day", vehicle_class="all (PCU)", value=v,
       unit="PCU/day", description=f"Expected traffic volume 2025, project {proj}", data_type="model forecast",
       survey_year=2025, source_page=pg, table_or_figure=f"Project evaluation sheet {proj}", confidence="high",
       notes="Model output, not a count.")

# ---------------------------------------------------------------------------
# 3. Travel speeds
# ---------------------------------------------------------------------------
def ts(**kw):
    add("travel_speeds", **kw)

T313 = [("Route-1", 15.9, "Summer", "AM 07:00", 11.4, 14.0), ("Route-1", 15.9, "Summer", "PM 17:00", 14.9, 12.5),
        ("Route-1", 15.9, "Winter", "AM 07:00", 10.9, 15.6), ("Route-1", 15.9, "Winter", "PM 17:00", 9.8, 13.4),
        ("Route-2", 15.2, "Summer", "AM 07:00", 15.5, 12.9), ("Route-2", 15.2, "Summer", "PM 17:00", 9.7, 11.1),
        ("Route-2", 15.2, "Winter", "AM 07:00", 18.4, 14.5), ("Route-2", 15.2, "Winter", "PM 17:00", 10.7, 11.8),
        ("Route-3", 15.5, "Summer", "AM 07:00", 13.2, 11.0), ("Route-3", 15.5, "Summer", "PM 17:00", 8.9, 13.9),
        ("Route-3", 15.5, "Winter", "AM 07:00", 14.2, 11.5), ("Route-3", 15.5, "Winter", "PM 17:00", 7.2, 12.2)]
for r, L, season, per, s1, s2 in T313:
    for d, v in (("Start -> End (first run from 07:00 / 17:00)", s1), ("End -> Start (return run)", s2)):
        ts(metric="average travel speed (GPS probe car)", location=f"{r} (length {L} km; route drawn only on map, Table 3.12)",
           direction=d, time_period=f"{season} {'morning peak start 07:00' if per.startswith('AM') else 'evening peak start 17:00'}",
           vehicle_class="car (GPS probe)", value=v, unit="km/h",
           description=f"{r} {season} {per} {d}", data_type="observed", survey_year="2019 per text; table dates Sep 2020 / Dec 2021",
           source_file=J22, source_page=144, table_or_figure="Table 3.13", confidence="high",
           notes="Air Pollution Control Phase 3 project survey. Which roads each route uses is shown only on the map in Table 3.12; text says peak speeds 7.2-14.9 km/h overall.")
T315 = [(1, 9.8, "North->South", 48, 12.3), (1, 9.8, "South->North", 40, 14.7), (2, 7.8, "North->South", 28, 16.7),
        (2, 7.8, "South->North", 52, 9.0), (3, 12.4, "East->North", 21, 36.3), (3, 12.4, "North->East", 20, 37.2),
        (4, 14.1, "West->East", 61, 13.9), (4, 14.1, "East->West", 62, 13.6), (5, 13.5, "West->East", 56, 14.5),
        (5, 13.5, "East->West", 35, 23.2), (6, 8.3, "West->East", 31, 16.2), (6, 8.3, "East->West", 33, 15.3),
        (7, 10.9, "North->South", 48, 13.6), (7, 10.9, "South->North", 33, 20.1)]
for r, L, d, mins, sp in T315:
    pa_note = {4: "Table 3.19 (p153) says Route-4 has many U-turn slots on Peace Ave.",
               5: "Table 3.19 (p153) says Route-5 has unsignalised pedestrian crossings and humps on Peace Ave.",
               6: "Route-6 has many U-turn slots and unsignalised crossings (Table 3.19); road name not stated."}.get(r, "")
    ts(metric="average travel speed (video probe car, off-peak)", location=f"Route {r} (length {L} km)", direction=d,
       time_period="off-peak 15:00-17:00", vehicle_class="car (probe)", value=sp, unit="km/h",
       description=f"JICA 2021 GoPro travel-speed run, route {r}, {d}", data_type="observed", survey_year=2021,
       source_file=J22, source_page=148, table_or_figure="Table 3.15", confidence="high",
       notes=("Travel time printed in a column headed 'Travel Speed (min)'; " f"time = {mins} min. ") + pa_note)
    ts(metric="travel time (video probe car, off-peak)", location=f"Route {r} (length {L} km)", direction=d,
       time_period="off-peak 15:00-17:00", vehicle_class="car (probe)", value=mins, unit="min",
       description=f"Travel time route {r}, {d}", data_type="observed", survey_year=2021, source_file=J22, source_page=148,
       table_or_figure="Table 3.15", confidence="high", notes="Column header misprinted as 'Travel Speed (min)'.")
ts(metric="average travel speed, network (model)", location="UB road network", time_period="day", value=27, unit="km/h",
   description="Average travel speed 2007 (STRADA model)", data_type="model estimate", survey_year=2007, source_file=MP,
   source_page=25, table_or_figure="Table 6.8", confidence="high")
ts(metric="average travel speed, network (forecast)", location="UB road network", time_period="day", value=12, unit="km/h",
   description="Forecast average speed 2030, trend scenario with roads only", data_type="model forecast", survey_year=2030,
   source_file=MP, source_page=25, table_or_figure="Table 6.8", confidence="high")
for route, d, vt, v98, v07 in [("Peace Avenue", "East", "Car", 41.1, 25.4), ("Peace Avenue", "West", "Car", 42.4, 25.7),
                               ("Khovagakchid-Ihk Toiruu", "East", "Car", 30.3, 21.3), ("Khovagakchid-Ihk Toiruu", "West", "Car", 29.0, 20.9),
                               ("IKH Toiruu", "South", "Car", 40.9, 19.1), ("IKH Toiruu", "North", "Car", 24.5, 20.3),
                               ("Naray Zam", "East", "Car", 42.3, 31.7), ("Naray Zam", "West", "Car", 41.2, 19.7),
                               ("UBIS-Yarmag", "East", "Bus", 35.7, 21.4), ("UBIS-Yarmag", "West", "Bus", 31.9, 20.1),
                               ("IBIS-Chingehei", "East", "Bus", 24.1, 16.8), ("IBIS-Chingehei", "West", "Bus", 24.1, 18.0)]:
    for yr, v in ((1998, v98), (2007, v07)):
        ts(metric="average travel speed", location=route, direction=d, time_period="not stated", vehicle_class=vt, value=v,
           unit="km/h", description=f"Travel speed {route} {d}bound, {vt}, {yr}", data_type="observed",
           survey_year=yr, source_file=MP, source_page=19, table_or_figure="Table 6.7", confidence="high",
           notes="Checked against rendered page image.")
EAS = """1 Morning 34.1 29.0 17.7|1 Afternoon 11.4 7.2 10.5|1 Evening 9.1 15.8 14.4|1 Night 22.5 33.0 21.4|
2 Morning 20.4 33.4 25.3|2 Afternoon 16.6 11.9 23.9|2 Evening 13.8 17.0 21.3|2 Night 25.3 32.0 29.4|
3 Morning 37.5 38.5 35.1|3 Afternoon 33.6 36.2 33.6|3 Evening 29.4 29.2 30.4|3 Night 29.3 33.7 32.9|
4 Morning 17.6 26.7 19.1|4 Afternoon 18.5 16.8 16.3|4 Evening 12.7 14.7 13.2|4 Night 24.4 27.0 26.4|
5 Morning 17.1 30.6 25.8|5 Afternoon 20.0 20.2 18.2|5 Evening 11.8 11.5 19.6|5 Night 24.7 25.4 28.3|
6 Morning 57 45.3 21|6 Afternoon 35.9 19.4 26.1|6 Evening 9.4 15.0 9.3|6 Night 55.8 49.9 32.8"""
CAT = {"1": "Cat.1: dense roadside activity, e.g. near biggest market/shopping centres", "2": "Cat.2: 4+ lanes in ger district",
       "3": "Cat.3: 2-4 lanes in ger district", "4": "Cat.4: 4+ lanes outside ger district",
       "5": "Cat.5: 2-4 lanes outside ger district", "6": "Cat.6: higher-speed, better-condition, lower-density roads"}
TIMES = {"Morning": "07:30-09:30", "Afternoon": "12:30-14:30", "Evening": "18:00-20:00", "Night": "22:00-24:00"}
for item in EAS.replace("\n", "").split("|"):
    c, t, a, b, w = item.split()
    for lab, v in (("November weekday", a), ("November weekend", b), ("December weekday", w)):
        ts(metric="average travel speed by road category (GPS)", location=f"UB roads, {CAT[c]}", time_period=f"{t} {TIMES[t]}, {lab}",
           vehicle_class="car (3 GPS probe cars)", value=float(v), unit="km/h",
           description=f"EASTS 2013 Table 3, road category {c}, {t}, {lab}", data_type="observed",
           survey_year="not stated (before the Aug 2012 plate restriction; published 2013)", source_file=EA, source_page=3,
           table_or_figure="Table 3", confidence="high", notes="Peace Avenue is not named; category 1/4 are the closest analogues.")
# Annex 2012 travel time: Peace Ave x Narni  <->  Sapporo roundabout segment
for d, dist, runs, pg, tab in [("Peace Ave/Narni St intersection -> Sapporo roundabout (westbound, Route-1/A, IS-2 to IS-1)", 1.27,
                                [("M-First", 0.04), ("M-Third", 0.04), ("I-Second", 0.18), ("E-First", 0.34), ("E-Third", 0.27)], 191, "Route-1 /A/ summary (AN-185), check points 3->4"),
                               ("Sapporo roundabout -> Peace Ave/Narni St intersection (eastbound, Route-1/B, IS-1 to IS-2)", 1.21,
                                [("M-Second", 0.14), ("I-First", 0.06), ("I-Third", 0.07), ("E-Second", 0.12)], 192, "Route-1 /B/ summary (AN-186), check points 4->5")]:
    for run, h in runs:
        per = {"M": "morning peak 09:00-11:00", "I": "off-peak 13:00-15:00", "E": "evening peak 18:00-20:00"}[run[0]]
        ts(metric="segment travel time (floating car)", location=f"Peace Avenue segment ({dist} km)", direction=d,
           time_period=f"{per}, run {run}", vehicle_class="car (probe)", value=h, unit="hours (decimal, 2 d.p.)",
           description=f"2012 travel time survey, Route-1, {d}, {run}", data_type="observed", survey_year=2012,
           survey_date="2012-05-14", source_file=ANX, source_page=pg, table_or_figure=tab, confidence="medium",
           notes=("Unit not printed; decimal hours inferred because raw sheet p182 shows 9:19:19->9:31:00 for a printed 0.19. "
                  "Segment assumed to lie on Peace Avenue (both ends are Peace Ave intersections) - inference. Survey periods per annex p15. "
                  "Rounded to 0.01 h (36 s), so short times are imprecise."))

# ---------------------------------------------------------------------------
# 4. Public transport
# ---------------------------------------------------------------------------
def pt(metric, value, unit, desc, page, tab, year, src=J22, conf="high", dt="reported", loc="Ulaanbaatar", notes=""):
    add("public_transport", metric=metric, location=loc, value=value, unit=unit, description=desc, data_type=dt,
        survey_year=year, source_file=src, source_page=page, table_or_figure=tab, confidence=conf, notes=notes)

pt("number of bus routes", 98, "routes", "UB City has 98 operating bus routes", 123, "Section 3.2.2(1) text", "2021 (study year)",
   notes="p122 says '98 buses operate' - read as 98 routes given p123.")
pt("total bus route length", ">2000", "km", "Route length has reached more than 2,000 km", 123, "Section 3.2.2(1) text", "2021 (study year)")
pt("bus companies", 19, "companies", "19 bus companies", 122, "Section 3.2.1(2) text", "2021 (study year)")
pt("bus fleet", "about 980", "vehicles", "19 companies operating about 980 vehicles", 122, "Section 3.2.1(2) text", "2021 (study year)")
pt("max overlapping bus routes on one road", 31, "routes", "Maximum of 31 bus routes overlapping", 122, "Section 3.2.1(1) text / Figure 3.30", "2021 (study year)")
pt("bus routes using one bus stop on Peace Avenue", 28, "routes", "On Peace Avenue, 28 bus routes use one bus stop", 122,
   "Section 3.2.1(1) text", "2021 (study year)", loc="Peace Avenue (stop not named)")
pt("bus priority lane length in city centre", 7, "km", "City centre has a 7-km bus priority lane (private cars use it when congested)", 122,
   "Section 3.2.1(1) text", "2021 (study year)", loc="City centre (partly Peace Avenue per p124/p205)")
pt("buses planned for replacement", 524, "vehicles", "524 vehicles planned for replacement in 2021 (12-year age limit)", 122, "Section 3.2.1(2) text", 2021)
pt("bus operating deficit", 8.8, "billion MNT", "UB City deficit for bus operations in 2020", 122, "Section 3.2.1(3) text", 2020)
pt("city subsidy share of bus operating cost", 57, "%", "UB City subsidises operating costs of bus operators equivalent to 57%", 123, "Section 3.2.1(3) text", "2021 (study year)")
pt("bus subsidy share of city budget", 15, "% of UB City total budget", "Subsidy accounts for 15% of city budget", 123, "Section 3.2.1(3) text", "2021 (study year)")
pt("bus fare", 500, "Tg per trip", "Fare setting used in demand model (current price)", 193, "Table 4.10", "2021 (study year)")
pt("electric bus fare", 300, "Tg per trip", "Fare setting used in demand model", 193, "Table 4.10", "2021 (study year)")
pt("households using public transport >5 times/week or daily", 23.2, "% of households", "HIS 2019", 138, "Figure 3.40 / text", 2019)
pt("respondents not using public transport", 16.0, "% of respondents", "HIS 2019", 139, "Figure 3.40 / text", 2019)
pt("respondents rarely using public transport", 43.8, "% of respondents", "HIS 2019", 139, "Figure 3.40 / text", 2019)
pt("bus lane entry violations enforced", 465799, "violations/year", "Entry to bus lane, 88.7% of all enforced violations", 113, "Table 3.1 (Number of Traffic Violations Enforced in 2019)", 2019)
pt("planned public transport capacity (UBMP2040)", 1200000, "people/day", "Plan to transport 1,200,000 people/day, double current capacity", 64, "Section 2.2.3(3) text", "plan (2040)", dt="plan")
pt("BYD Peace Avenue rail proposal ridership", 210000, "pax/day", "BYD proposes 14 stations along Peace Avenue; 210,000 pax/day estimated", 78, "Table 2.14", "proposal (2021)", dt="proposal estimate", loc="Peace Avenue")
pt("mass transit design demand, max section 2040", "65000-80000", "passengers/day/direction", "Necessary capacity at maximum section in 2040", 213, "Section 4.4.1 text", 2040, dt="model forecast")
pt("peak hour concentration ratio (assumed)", 13, "%", "Assumed peak-hour share of daily passengers for mass transit sizing", 213, "Section 4.4.1 text", 2040, dt="assumption")
pt("peak passengers per hour per direction 2040", "8500-10500", "PPHPD", "Derived by JICA from 65-80k/day and 13% peak ratio", 213, "Section 4.4.1 text", 2040, dt="model forecast")
pt("exclusive bus lane project cost", 11, "mil. USD", "C1 Maintenance of bus exclusive lane (Ard Ayush, Narnii Rd)", 295, "Project evaluation sheet C1", "plan", dt="plan")
pt("ADB loan for Peace Avenue / public transport", 7, "million USD", "ADB project 2022-2027 incl. improvement of Peace Ave and PT on Peace Street", 87, "Table 2.20", "2022", dt="plan", loc="Peace Avenue")
# master plan 2007
pt("bus passengers per day (fare-paying count)", 435000, "passengers/day", "Average, excluding free riders and season-ticket students", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("bus passengers per day (HIS estimate)", "about 1.1 million", "passengers/day", "Estimate from 2007 Household Interview Survey", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("bus operators", "3 state-owned, 9 cooperatives, 38 private", "operators", "Bus service providers", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("bus fleet", 1725, "units", "Total bus units: 623 large buses + 1,102 minibuses", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("large buses in fleet", 623, "units", "", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("minibuses in fleet", 1102, "units", "", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("large buses in use", 77, "%", "Share of large buses currently in use", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("minibuses in use", 41, "%", "Share of minibuses currently in use", 13, "Section 6.2 3)(1) text", 2007, src=MP)
pt("bus fare", 200, "Tg/trip", "Fare level 2007", 13, "Section 6.2 3)(1) text", 2007, src=MP)
for bt, routes, units, trips, km, pax, fare, sub, tot in [("Large", 47, 483, 15, 192, 357, 68, 112, 180), ("Minibus", 34, 446, 16, 219, 151, 42, 3, 45),
                                                          ("Total", 81, 929, 15, 203, 258, None, None, None)]:
    for m, v, u in (("number of routes", routes, "routes"), ("number of bus units", units, "units"),
                    ("trips per bus per day", trips, "trips/bus/day"), ("km run per bus per day", km, "km/bus/day"),
                    ("passengers per bus per day", pax, "passengers/bus/day"), ("fare revenue per bus per day", fare, "000 tug/bus/day"),
                    ("subsidy per bus per day", sub, "000 tug/bus/day"), ("total revenue per bus per day", tot, "000 tug/bus/day")):
        if v is None:
            continue
        pt(f"{m} ({bt})", v, u, f"Bus performance indicator, {bt}", 13, "Table 6.5 (Bus Performance Indicators 2007)", 2007, src=MP,
           notes="Source: Transport Department, UB City. Checked on rendered page image.")
pt("LRT Line 1 (Peace Avenue) proposed length", 26.6, "km", "Incl. 5.0 km underground in CBD; 17 stations", 14, "Section 6.2 3)(3) text", "plan (2009)", src=MP, dt="plan", loc="Peace Avenue corridor")
pt("LRT Line 1 demand if free", 700000, "passengers/day (2030)", "Tentative fare-ridership analysis", 15, "Figure 6.10 / text", 2030, src=MP, dt="model forecast")
pt("LRT Line 1 demand at revenue-maximising fare 300 Tg", 300000, "passengers/day (2030)", "Tentative fare-ridership analysis", 15, "Figure 6.10 / text", 2030, src=MP, dt="model forecast")

# ---------------------------------------------------------------------------
# 5. Mode share and trips
# ---------------------------------------------------------------------------
def ms(metric, value, unit, desc, page, tab, year, src=J22, conf="high", dt="reported", period="day", notes="", vc=""):
    add("mode_share_and_trips", metric=metric, location="Ulaanbaatar", value=value, unit=unit, description=desc, data_type=dt,
        survey_year=year, source_file=src, source_page=page, table_or_figure=tab, confidence=conf, time_period=period,
        notes=notes, vehicle_class=vc)

for yr, pop, trips, rate in ((2020, 1499, 5109, 3.41), (2025, 1683, 5920, 3.52), (2030, 1867, 6692, 3.58), (2040, 2090, 8295, 3.97)):
    dt = "model base year" if yr == 2020 else "model forecast"
    ms("total person trips per day", trips, "000 trips/day", f"Demand model, {yr}", 195, "Table 4.12", yr, dt=dt)
    ms("trip rate", rate, "trips/person/day", f"Demand model, {yr}", 195, "Table 4.12", yr, dt=dt)
for yr, prv, pub, wlk in ((2020, 1726, 2460, 923), (2025, 1936, 2741, 1244), (2030, 2239, 3144, 1310), (2040, 2796, 3859, 1640)):
    dt = "model base year" if yr == 2020 else "model forecast"
    for m, v in (("Private", prv), ("Public", pub), ("Walk", wlk)):
        ms("person trips by mode", v, "000 trips/day", f"Demand model, {yr}, mode = {m}", 195, "Figure 4.8", yr, dt=dt,
           conf="medium", vc=m, notes="Bar-chart data labels (also present in PDF text layer); sums match Table 4.12 totals.")
for g, pub, prv in (("I (lowest 20%)", 17.2, 33.7), ("II", 26.7, 32.1), ("III", 16.7, 43.0), ("IV", 21.0, 54.4), ("V (top 20%)", 10.8, 60.8)):
    ms("share of public modes by income group", pub, "%", f"HIS 2019, income group {g}", 134, "Table 3.9", 2019, vc="Public modes",
       notes="Public+private do not sum to 100%; remainder presumably walking/other (not stated).")
    ms("share of private modes by income group", prv, "%", f"HIS 2019, income group {g}", 134, "Table 3.9", 2019, vc="Private modes")
ms("households with vehicles", 72.2, "% of households", "HIS 2019 (600 households)", 130, "Table 3.5", 2019)
ms("HIS sample size", 600, "households", "Household interview survey 2019", 128, "Section 3.3.1(2)2) text", 2019)
for g, a, b in (("I", 73.0, 57.9), ("II", 58.7, 74.2), ("III", 66.1, 70.8), ("IV", 72.0, 64.8), ("V", 64.5, 61.7)):
    ms("car+motorcycle ownership by income group", a, "% of households", f"Income group {g}, 2019", 132, "Table 3.8", 2019)
    ms("car+motorcycle ownership by income group", b, "% of households", f"Income group {g}, 2007", 132, "Table 3.8", 2007)
# master plan 2007
for mode, t in (("Walking", 1031), ("Car", 816), ("Taxi", 311), ("Bus", 1127), ("Others", 88), ("Total", 3373)):
    ms("person trips by mode", t, "000 trips/day", f"2007 HIS, mode {mode}", 1, "Table 6.1", 2007, src=MP, vc=mode)
for mode, s1, s2 in (("Walking", 30.6, None), ("Car", 24.2, 34.8), ("Taxi", 9.2, 13.3), ("Bus", 33.4, 48.1), ("Others", 2.6, 3.8)):
    ms("mode share incl. walking", s1, "%", f"2007, {mode}", 1, "Table 6.1", 2007, src=MP, vc=mode)
    if s2 is not None:
        ms("mode share excl. walking", s2, "%", f"2007, {mode}", 1, "Table 6.1", 2007, src=MP, vc=mode)
ms("trip rate incl. walking", 3.9, "trips/person/day", "2007 HIS", 2, "Section 6.1 2) text", 2007, src=MP)
ms("trip rate excl. walking", 2.7, "trips/person/day", "2007 HIS", 2, "Section 6.1 2) text", 2007, src=MP)
ms("peak travel periods", "07-08, 12-13, 17-18", "clock hours", "Peaks in hourly trip starts (Figure 6.3)", 3, "Section 6.1 2) d) text", 2007, src=MP, period="peaks")
ms("average trip time", 29, "min", "All purposes, 2007 HIS", 3, "Table 6.2", 2007, src=MP)
ms("average trip distance", 3.9, "km", "All purposes, 2007 HIS", 3, "Table 6.2", 2007, src=MP)
for mode, tmin, dkm in (("Walking", 14, 1.3), ("Car", 28, 4.9), ("Minibus", 39, 5.4), ("Standard bus", 43, 5.4), ("Taxi", 27, 3.4)):
    ms("average trip time by mode", tmin, "min", f"2007 HIS, {mode}", 3, "Table 6.2", 2007, src=MP, vc=mode)
    ms("average trip distance by mode", dkm, "km", f"2007 HIS, {mode}", 3, "Table 6.2", 2007, src=MP, vc=mode)
ms("total trips 2030 (forecast)", 5486, "000 trips/day", "Trend scenario, roads only (excl. walking per 2007 base 2,288)", 25, "Table 6.8", 2030, src=MP, dt="model forecast")
ms("total trips (excl. walking)", 2288, "000 trips/day", "2007 base in traffic impact analysis", 25, "Table 6.8", 2007, src=MP)

# ---------------------------------------------------------------------------
# 6. Vehicles and population
# ---------------------------------------------------------------------------
def vp(metric, value, unit, desc, page, tab, year, src=J22, conf="high", dt="reported", loc="Ulaanbaatar", notes=""):
    add("vehicles_and_population", metric=metric, location=loc, value=value, unit=unit, description=desc, data_type=dt,
        survey_year=year, source_file=src, source_page=page, table_or_figure=tab, confidence=conf, notes=notes)

vp("registered vehicles", 604818, "vehicles", "Total registered in UB City as of 1 October 2020", 105, "Section 3.1.1(3)1) text", 2020)
vp("registered vehicle growth 2016-2020", 7.7, "% per year (average)", "Average annual increase 2016-2020", 105, "Section 3.1.1(3)1) text", "2016-2020")
vp("registered vehicle growth since 2010", 9.5, "% per year", "Annual growth since 2010 (vs 1.5%/yr road network)", 114, "Section 3.1.3(1) text / Figure 3.18", "2010-2020")
for yr, g in zip(range(2010, 2021), [15, 20, 15, 6, 5, 8, 5, 9, 4, 12, 6]):
    vp("registered vehicle annual growth", g, "%", f"Growth ratio label for {yr} in bar chart", 105, "Figure 3.3", yr, conf="medium",
       notes="Read from chart labels on rendered image; bar heights (vehicle numbers) are not labelled.")
for yr, n in zip(range(2010, 2021), [162710, 209791, 228952, 257498, 297008, 331564, 339626, 365819, 401725, 422652, 408727]):
    vp("vehicles inspected", n, "vehicles", f"Vehicles inspected in {yr}", 106, "Figure 3.4", yr, conf="medium",
       notes="Read from chart labels on rendered image (labels also in text layer). Text: 9.6%/yr growth.")
for band, n, pc in (("less than 3 years", 22549, "3.7"), ("4 to 6 years", 24353, "4"), ("7 to 9 years", 133648, "22"), ("over 10 years", 424268, "70.2")):
    vp("vehicle age distribution", n, "vehicles", f"Vehicles aged {band} ({pc}%)", 106, "Figure 3.5", 2020, conf="medium",
       notes="Read from infographic; text says '22% are 7 to 8 years old' while figure says 7 to 9 years.")
vp("registered vehicles (Table 3.1)", 605, "thousand vehicles", "Vehicle registration number used for road density comparison", 114, "Table 3.1 (Comparison of Road Density)", 2020)
vp("population (Table 3.1)", 1597290, "persons", "UB City population used in road-density comparison; also in summary p7 as 2020", 114, "Table 3.1 (Comparison of Road Density)", 2020,
   notes="Differs from NSO resident population 1,499,140 (Table 4.1) - see conflicts.")
vp("road density", 2.116, "km/km2", "UB City (Khoroo area 376 km2)", 114, "Table 3.1", "2020")
vp("road network length, centre", 779.2, "km", "Arterial 148.7 + feeder 226.0 + district 404.5", 104, "Figure 3.1 / text", "UBRD2030 data")
vp("primary arterial road length", 93.6, "km", "Primary arterial roads (incl. Peace Ave, Chinggis Ave)", 104, "Figure 3.1", "UBRD2030 data")
for dist, a, b, c in [("UB Total", 749427, 1161785, 1499140), ("Khan Uul", 70442, 112055, 195927), ("Baganuur", 20318, 26905, 29342),
                      ("Bayanzurkh", 144712, 265997, 367679), ("Nalaikh", 23207, 31458, 38690), ("Sukhbaatar", 92224, 136917, 144616),
                      ("Bayangol", 137507, 185104, 231517), ("Bagakhangai", 3486, 3647, 4463), ("Chingeltei", 104203, 147438, 151203),
                      ("Songinokhairkhan", 153328, 252264, 335703)]:
    for yr, v in ((2000, a), (2010, b), (2020, c)):
        vp("population", v, "persons", f"Population of {dist}, {yr}", 185, "Table 4.1", yr, loc=dist, notes="Source: National Statistics Office (1212.mn)")
for case, vals in (("Do Nothing", (1683, 1867, 2090)),):
    for yr, v in zip((2025, 2030, 2040), vals):
        vp("population forecast", v, "thousand persons", f"UB City night-time population, {case} case", 188, "Table 4.5", yr, dt="model forecast")
vp("population forecast (NSO)", 2510517, "persons", "NSO estimate for UB City 2040", 187, "Table 4.2", 2040, dt="forecast")
vp("population forecast (MP2040)", 2014200, "persons", "MP2040 assumed UB population 2040", 187, "Table 4.2", 2040, dt="plan assumption")
vp("registered vehicles", "about 92,700", "vehicles", "Registered vehicles in the city, 2007", 2, "Section 6.1 1) text", 2007, src=MP)
vp("registered vehicle growth 2001-2007", 11.6, "% (as printed: 'increased by 11.6% between 2001 and 2007')", "Ambiguous whether per year or total", 2, "Section 6.1 1) text", "2001-2007", src=MP, conf="medium")
vp("GDP per capita UB City", 16314.1, "1,000 MNT", "GDP per capita 2020", 187, "Table 4.3", 2020)

# ---------------------------------------------------------------------------
# 7. Signals and policy
# ---------------------------------------------------------------------------
def sp(metric, value, unit, desc, page, tab, year, src=J22, conf="high", dt="reported", loc="Ulaanbaatar", notes="", period=""):
    add("signals_and_policy", metric=metric, location=loc, value=value, unit=unit, description=desc, data_type=dt,
        survey_year=year, source_file=src, source_page=page, table_or_figure=tab, confidence=conf, notes=notes, time_period=period)

sp("total intersections", 408, "intersections", "Current total number of intersections", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("signal-controlled intersections", 154, "intersections", "Number of signal-controlled intersections", 109, "Section 3.1.1(5) text", "2021 (study year)",
   notes="Summary (p9, Table 3.1) instead says 154 intersections (38%) are NOT signalized - see conflicts.")
sp("signals controllable from Traffic Control Center", 88, "traffic signals", "Can be controlled directly from TCC", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("signals off-line (police control)", 66, "traffic signals", "Off-line; police officers in charge", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("LED signals installed", 154, "LED signals", "Increased from 47 initially (2010)", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("CCTV cameras (TCC)", 44, "cameras", "Increased from 29 initially", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("traffic control system installation year", 2010, "year", "Korean-provided traffic control system and signals installed", 109, "Section 3.1.1(5) text", 2010)
sp("initial TCC equipment", "47 LED signals, 29 CCTV, 52 sensing devices, 12 speed cameras", "count", "Initial installation", 109, "Section 3.1.1(5) text", 2010)
sp("detector-based signal control", "not in operation", "status", "Loop coils at West/East Side intersections not working in winter; sensor control not in operation", 109, "Section 3.1.1(5) text", "2021 (study year)")
sp("number-plate (number coding) restriction start", "2012-08-22", "date", "Number coding under Comprehensive Congestion Reduction Program", 111, "Section 3.1.2(1) text", 2012)
sp("number-plate restriction hours", "08:00-20:00", "clock time (12 h)", "Traffic control time", 111, "Section 3.1.2(1) text", "2021 (study year)")
sp("number-plate restriction digits", "Mon 1,6; Tue 2,7; Wed 3,8; Thu 4,6 [sic]; Fri 5,0", "last plate digit by weekday", "As printed; Thursday '4, 6' is probably a typo for 4, 9 (not confirmed)", 111, "Section 3.1.2(1) text", "2021 (study year)", conf="medium")
sp("number-plate restriction fine", 20000, "MNT", "Fine for violators", 111, "Section 3.1.2(1) text", "2021 (study year)")
sp("number-plate restriction seasons", "Summer 4/15-10/15; Winter 10/15-4/15 (different areas)", "dates", "Area coverage depends on season (map only)", 111, "Figure 3.12", "2021 (study year)")
sp("electric cars and plate restriction", "exempt; allowed in bus priority lane", "rule", "Electric cars (e.g. Nissan Leaf) not subject to plate coding and may drive in bus priority lane", 124, "Section 3.2.2(1)2) text", "2021 (study year)")
sp("truck restriction", "some city-centre roads closed to trucks all day (<=3.5 t with permit); others closed 11:00-20:00", "rule", "Heavy vehicle restrictions (map)", 111, "Figure 3.13 / text", "2021 (study year)")
for typ, n, pc in (("Signal disregard", 781, 0.1), ("Entry to bus lane", 465799, 88.7), ("Stop sign violation", 38778, 7.4),
                   ("Parking violation", 10807, 2.1), ("Stop inside intersection (yellow box)", 8854, 1.7), ("Total", 525019, 100.0)):
    sp("traffic violations enforced", n, "violations/year", f"{typ} ({pc}%)", 113, "Table 3.1 (Number of Traffic Violations Enforced in 2019)", 2019,
       notes="Column-to-category alignment read from text layer; percentages match.")
sp("saturation flow (through / through+turn)", 2000, "PCU/green time (as printed; per lane per hour of green implied)", "Basic saturation flow used in flow-ratio analysis", 150, "Section 3.3.2(3)1) text", "2021 (study year)", dt="assumption")
sp("saturation flow (left / right turn lanes)", 1800, "PCU/green time (as printed)", "Basic saturation flow for turning lanes", 150, "Section 3.3.2(3)1) text", "2021 (study year)", dt="assumption")
sp("heavy vehicle ratio assumed", 5, "%", "Assumed in flow-ratio analysis", 151, "Table 3.17", "2021 (study year)", dt="assumption")
sp("roundabout capacity assumed", 25000, "veh/day/lane", "From German practice (Brilon 2011)", 150, "Section 3.3.2(3)1) text", "2021 (study year)", dt="assumption")
sp("intersections with flow ratio > 0.9 at peak", 15, "intersections", "Of 20 analysed; 8 exceed 1.0", 151, "Section 3.3.2(3)2) text", "2021 (study year)")
sp("example signal cycle length", 120, "sec", "Cycle length in the example flow-ratio analysis form (intersection not named)", 152, "Figure 3.49", "2021 (study year)", conf="medium",
   loc="Unnamed example intersection (intersection flow ratio 0.970 = Sapporo's value in Table 3.18; identification is our inference)",
   notes="Effective green times 45/22/43/10/20 s for phases 1-5.")
for ph, g in ((1, 45), (2, 22), (3, 43), (4, 10), (5, 20)):
    sp("example effective green time", g, "sec", f"Phase {ph} effective green, example analysis form", 152, "Figure 3.49", "2021 (study year)", conf="medium",
       loc="Unnamed example intersection (probably Sapporo - inference)", period=f"phase {ph}")
sp("self-actuated signal congestion reduction (reference)", 20, "%", "Average congestion reduction reported in Moscow example", 21, "Table 6.1 note", "reference", dt="external reference")
sp("on-street parking fee (nearby paid parking)", "about 1000", "MNT/hour", "Typical paid parking fee", 113, "Section 3.1.2(4) text", "2021 (study year)")
sp("willingness to pay for parking (median)", 876, "MNT/hour", "CVM, HIS 2019 (mean 1024 MNT/h)", 141, "Section 3.3.1(11) text", 2019)
sp("signalized intersections", 48, "intersections", "UB City signalized intersections, 22 with old 1970s-80s signals", 19, "Section 6.4 1)(2) text", 2007, src=MP)
sp("signal control type", "isolated fixed-time, no coordination", "description", "All signals isolated fixed-time; timing not optimized", 19, "Section 6.4 1)(2) text", 2007, src=MP)
for lab, n in (("Signal by JICA Project", 10), ("Signal by JICS Project", 13), ("Old Signal", 22)):
    sp("signalized intersections by origin", n, "intersections", lab, 20, "Figure 6.12", 2007, src=MP,
       notes="Legend counts sum to 45, text says 48.")
sp("planned ATC system", "22 vehicle detector locations, 26 CCTV, 2 VMS at East Cross and West Cross", "description", "Area traffic control planned (2009)", 20, "Section 6.4 1)(4) text", "plan (2009)", src=MP, dt="plan")
sp("one-way pair at Sukhbaatar Square", "Sukhbaatar St one-way southbound to Peace Ave; Ikh Surguuli one-way northbound from Peace Ave", "rule", "Reduces congestion at Peace Ave-Ikh Surguuli staggered intersection", 20, "Section 6.4 1)(3) text", 2007, src=MP, loc="Peace Avenue at Sukhbaatar Square")

# ---------------------------------------------------------------------------
# 8. Peace Avenue geometry
# ---------------------------------------------------------------------------
def pg(metric, value, unit, desc, page, tab, year, src=J22, conf="high", loc="Peace Avenue", notes="", dt="reported"):
    add("peace_avenue_geometry", metric=metric, location=loc, value=value, unit=unit, description=desc, data_type=dt,
        survey_year=year, source_file=src, source_page=page, table_or_figure=tab, confidence=conf, notes=notes)

pg("road class", "primary arterial (east-west)", "class", "Peace Ave is the primary E-W arterial (Chinggis Ave the N-S one)", 104, "Figure 3.1 text", "UBRD2030")
pg("number of lanes (western part)", 6, "lanes", "Peace Ave. No. of lanes, western part of UB", 202, "Table 4.14", 2019,
   notes="Table does not say whether 6 is the total for both directions; 3 per direction is our assumption (not stated).", conf="medium")
pg("number of lanes (eastern part)", 6, "lanes", "Peace Ave. No. of lanes, eastern part of UB", 202, "Table 4.14", 2019,
   notes="Same caveat as above.", conf="medium")
pg("volume/capacity ratio 2019", 3.3, "VCR", "Peace Ave VCR (>3 = congested all 12 daytime hours)", 197, "Section 4.3.1(1) text; Figure 3.2 label", 2019, dt="model estimate")
pg("Post Office intersection lanes", "inbound: 3 straight lanes + 3 left-turn lanes; outbound: 2 lanes", "lanes", "Intersection on Peace Ave in front of Post Office near Sukhbaatar Square", 162, "Figure 3.57 / text", "2021 (study year)",
   loc="Peace Avenue at Central Post Office / Sukhbaatar Square", conf="medium", notes="Lane counts are labels on an annotated photo.")
pg("lane use example", "no exclusive left-turn lane from the east; left turners occupy 1 of 3 lanes", "description", "Inefficient intersection shape example (intersection not named)", 162, "Figure 3.58 / text", "2021 (study year)", loc="Unnamed arterial intersection", conf="medium")
pg("Sapporo Intersection", "Peace Ave x Gurvaljin Road / Ard Ayush Road; signalized 4-leg since 2015 (was roundabout)", "description", "One of the most congested intersections on Peace Ave", 239, "Section 5.2 (3) text; sheet E2 p303", 2015,
   loc="Peace Avenue - Sapporo Intersection")
pg("West Cross Intersection", "Peace Ave x Ikh Toiruu (Baruun 4 zam)", "description", "Grade separation designed 2008, suspended", 305, "Project sheet E4", "2021 (study year)", loc="Peace Avenue - West Intersection", notes="Mongolian name Baruun 4 zam from Table 3.16 (p149).")
pg("East Side Intersection", "Peace Ave x Ikh Toiruu (Zuun 4 zam)", "description", "Flyover designed 2008, suspended", 302, "Project sheet E1", "2021 (study year)", loc="Peace Avenue - East Intersection", notes="Mongolian name Zuun 4 zam from Table 3.16 (p149).")
pg("Peace Ave x Narni Street intersection", "4-leg intersection, 14 counted movements incl. 2 U-turns", "description", "2012 turning movement count site IS-3", 145, "IS-3 diagram", 2012, src=ANX, loc="Peace Avenue - Narni Street")
pg("count station TC-7 location", "Peace Avenue between District No.1 (1st khoroolol) and Pharmacy No.25", "description", "2012 roadside count station", 276, "TC-7 data sheet header", 2012, src=ANX, loc="Peace Avenue - TC-7")
pg("25 pharmacy intersection", "signalized", "type", "Listed among subject intersections", 149, "Table 3.16", "2021 (study year)", conf="medium",
   loc="25 pharmacy Intersection", notes="Table does not say it is on Peace Avenue; TC-7 description (annex p276) links Pharmacy No.25 to Peace Avenue - inference.")
pg("order of intersections (partial)", "Sapporo -> West Intersection -> (Post Office / Sukhbaatar Square) -> East Side Intersection", "west-to-east order",
   "Sapporo is west of West Intersection on map Fig 3.6 (p107); text p162-163 describes 'Peace Ave from the West Intersection to the Post Office Intersection'; East Side placement by name and Fig 3.6 is inference",
   107, "Figure 3.6; text p162-163", "2019-2021", conf="low")
pg("bus priority lane", "exists on part of Peace Ave; separated by solid white line, reflective studs in places, cameras (some broken); right-turning cars may enter", "description",
   "Called 'priority' lane because right-turning private cars can enter", 205, "Section 4.4.1(3)1) text", "2021 (study year)")
pg("median strip", "present; reserved (not for lane expansion) as future mass transit construction yard", "description", "Median strip on Peace Ave", 207, "Section 4.4.1(3)1) text", "2021 (study year)")
pg("road width in centre", "narrow; elevated rail would require cutting lanes", "description", "Narrow width of Peace Ave in central area", 214, "Section 4.4.1 2)-2 text", "2021 (study year)")
pg("bottleneck features", "many U-turn slots, humps, unsignalised pedestrian crossings, lane reductions, roadside parking near bus stops (West Intersection - Post Office)", "description",
   "Bottleneck analysis conclusions for Peace Ave", 165, "Section 3.4.2 text; Table 3.19 p153", "2021 (study year)")
pg("pedestrian green time", "short (e.g. on Peace Ave)", "description", "Pedestrian signal timing at crosswalks is short", 171, "Section 3.5.3 text", "2021 (study year)")
pg("right of way", "wide road space including median and sidewalks (2009 view)", "description", "MP says ROW for mass transit along Peace Ave is available", 14, "Section 6.2 3)(3) text", 2009, src=MP)

# ---------------------------------------------------------------------------
# write
# ---------------------------------------------------------------------------
for name, rows in tables.items():
    for i, r in enumerate(rows, 1):
        r["record_id"] = f"{PREFIX[name]}{i:05d}"
    with open(os.path.join(OUT, name + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(name, len(rows))
print("unused data sheets:", [(sheets[k]["station"], sheets[k]["page"]) for k in range(len(sheets)) if k not in used_sheets])
print("problems:", problems)
