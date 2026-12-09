# Evidence data for the Peace Avenue (Enkh Taivny Urgun Chuluu) traffic simulation

This folder holds **real numbers taken from published reports**, so that the
assumed demand in the SUMO simulation can be replaced with something traceable.
Every row says exactly which PDF and which page it came from. Nothing here was
invented or "smoothed". Where we had to interpret something, the `confidence`
column says so and the `notes` column explains.

Source documents are listed in [sources.md](sources.md). The PDFs are not
stored here (copyright). Download them from the links in that file.

## Words you will meet

- **Traffic count**: people stand at a road and count passing vehicles, usually
  by vehicle type, in 15-minute or 1-hour blocks.
- **Direction**: "West-East" means vehicles travelling *from* west *to* east
  (eastbound).
- **Peak hour**: the busiest single hour of the day. Simulations are usually
  calibrated to it.
- **Peak hour factor (PHF)**: hourly volume ÷ (4 × busiest 15-minute volume
  in that hour). It shows how "peaky" traffic is inside the hour. None of the
  reports gives it (see "not found" below).
- **PCU (passenger car unit)**: a way to weight vehicles by how much road they
  use. A car = 1 PCU, a bus or truck counts as more than 1. "PCU/day" numbers are
  not the same as "vehicles/day".
- **OD (origin–destination)**: where trips start and end. An OD survey asks
  drivers where they came from and where they are going.
- **Turning movement count**: a count at an intersection that records, for each
  approach, how many vehicles turn left, go straight, turn right or make a U-turn.
- **VCR (volume/capacity ratio)**: traffic volume divided by road capacity.
  Above 1 the road is overloaded.
- **Flow ratio**: the signal-timing version of VCR. Above 0.9 the intersection
  can't cope.
- **LOS (level of service)**: grade A (free flow) to F (very congested), based
  on average delay per vehicle.
- **HIS (household interview survey)**: a questionnaire about every trip people
  in a sample of households made on one day.
- **Model forecast / model estimate**: a number produced by a computer demand
  model, *not* a count. Rows of this kind say so in `data_type`.

## Columns (the same in every CSV)

| column | meaning |
|---|---|
| `record_id` | unique ID, e.g. `TC00123` |
| `metric` | what is measured (e.g. "hourly traffic volume") |
| `location` | road, station or intersection |
| `direction` | travel direction, or the movement for intersections |
| `time_period` | hour (e.g. `8:00-9:00`), "16-hour total", "day", "peak hour", etc. |
| `vehicle_class` | vehicle type, or mode for trip data |
| `value` | the number (or short text) **exactly as printed**. Ranges are written like `50067-77094`. |
| `unit` | unit as given by the source |
| `description` | plain-language explanation of the row |
| `data_type` | `observed` (counted/measured), `model forecast`, `plan`, `assumption`, `reported` (a statement in the report), etc. |
| `survey_year` | year the data refers to (not the publication year) |
| `survey_date` | exact date if known (counts) |
| `source_file` | which PDF (see sources.md) |
| `source_page` | **PDF page index** (as used by `pdftotext -f N`), not the printed page number |
| `table_or_figure` | table/figure name in the source |
| `confidence` | `high` = read directly from a text table; `medium` = read from a figure/image, or the column/meaning needed interpretation; `low` = inferred |
| `notes` | caveats, cross-checks, interpretation |

## The files

| file | rows | what is in it |
|---|---|---|
| `traffic_counts.csv` | 2,581 | 2012 hourly counts by direction at 9 roadside stations, including **TC-7 Peace Avenue**; 16 h and 24 h totals by 14 vehicle classes; 2012 hourly **turning-movement counts at Peace Avenue × Narni Street (IS-3)** with class split per movement; 16 h movement totals at IS-1 and IS-2; 2019 daily volumes on Peace Ave (map); 2021 peak and off-peak intersection volumes (20 intersections); daily inflow at 5 major intersections; screenline totals; **model forecasts** in PCU/day (marked). |
| `travel_speeds.csv` | 159 | 1998 and 2007 Peace Ave car speeds; 2019–21 GPS peak speeds (3 routes); 2021 off-peak speeds (7 routes); 2012 floating-car times on the Peace Ave segment Narni St ↔ Sapporo; EASTS speeds by road type and time of day. |
| `public_transport.csv` | 57 | bus routes, fleet, operators, subsidy, fares, 28 routes at one Peace Ave stop, bus priority lane length, 2007 bus performance (passengers/bus/day etc.), mass-transit demand figures. |
| `mode_share_and_trips.csv` | 74 | 2007 trips by mode (HIS), trip rates, trip times and distances, peak periods; 2020–2040 modelled trips by private/public/walk; 2019 mode shares by income group; car ownership. |
| `vehicles_and_population.csv` | 72 | registered vehicles (604,818 in Oct 2020; 92,700 in 2007), annual growth, inspected vehicles 2010–2020, vehicle age, population by district 2000/2010/2020, forecasts. |
| `signals_and_policy.csv` | 103 | number of intersections and signals, Traffic Control Center equipment, plate-number restriction rules, truck restrictions, enforcement statistics, flow ratios, HCM delays and LOS, one example signal plan (120 s cycle), saturation-flow assumptions, 2007 signal inventory. |
| `peace_avenue_geometry.csv` | 19 | lanes (6 in the west and east parts), lane layout at the Post Office intersection, identities of the main intersections, bus priority lane, median, bottleneck features. |

### How the 2012 counts were extracted (`traffic_counts.csv`)
The annex prints an hourly summary table for each station and day (two
directions + total). We parsed these with a script. Each data sheet also has a
`НИЙТ/TOTAL` row with the 16 h (or 24 h) total for each of 14 vehicle classes.
We linked each data sheet to a day and direction by checking that its TOTAL
equals the sum of that direction's hourly column. All 36 roadside sheets and all
28 IS-3 movement sheets matched exactly. Every hourly row was also checked: the
two directions add up to the printed TOTAL column. The 15-minute by class
details (e.g. pages 276–284 for TC-7) were **not** extracted.

**IS-3 movement codes** (Peace Ave × Narni St, pages 145–176): the movement
*numbers* are exact. Their *meaning* comes from our reading of the colour
diagram on page 145 (north at top): approach 1 = from the east (westbound Peace
Ave), 2 = from the north, 3 = from the west (eastbound Peace Ave), 4 = from the
south. Within an approach, -1 = right turn, -2 = straight, -3 = left turn,
-4 = U-turn (approaches 1 and 3 only). These rows are therefore marked
`medium`. Check against the diagram before relying on the turn labels.

## Headline numbers (Peace Avenue first)

Rows with "(computed)" are our own arithmetic on extracted rows. Everything
else is printed in the source.

1. **TC-7 Peace Avenue (between 1st khoroolol and Pharmacy No.25), Monday 30 Apr 2012, 06:00–22:00:**
   69,530 vehicles = 36,201 eastbound + 33,329 westbound (annex p285 hourly table; class totals p282, p284).
2. **TC-7 hourly, Monday 30 Apr 2012:** 08–09 h 4,619 veh/h (2,622 eastbound / 1,997 westbound);
   busiest hour 11–12 h 5,165 (3,121 / 2,044); 17–18 h 5,005 (2,636 / 2,369). Sunday 29 Apr: 08–09 h only 2,458; busiest hour 16–17 h 4,721 (annex p280, p285).
3. **TC-7 vehicle mix, Monday, 16 h (computed from p282/p284):** eastbound 84.0% cars, 9.6% buses (micro + small + large; 1,470 large buses), 6.2% trucks.
   Westbound 87.5% cars, 7.6% buses (1,169 large), 4.7% trucks. Motorbikes and bicycles are under 0.1%.
4. **IS-3 Peace Ave × Narni St, Monday 30 Apr 2012:** 87,705 vehicles enter in 16 h. Busiest hour 13–14 h: 6,616 veh/h. 08–09 h: 6,030.
   Eastbound straight-through on Peace Ave (3-2) is 1,686 veh/h at 08–09 h; westbound straight-through (1-2) is 1,472 (annex p176).
5. **2019 Peace Avenue daily volumes:** 50,067–77,094 veh/day (jica_2022 p106). The map gives 76,274 at Sapporo and 60,052 at West Intersection (p107, figure).
6. **Peace Ave lanes:** 6 in the western part and 6 in the eastern part (jica_2022 Table 4.14, p202). The table doesn't say if this is per direction or total.
   Table 4.14 also gives 88,700 veh/day (west) and 61,300 veh/day (east) on Peace Ave for 2019.
7. **Peak-hour intersection volumes (2021, unit not printed):** Sapporo 6,418, West Intersection 5,676, 25 Pharmacy 6,003, East Intersection 6,030, Central Post Office 5,549.
   Flow ratios at those intersections are 0.80–1.03 (jica_2022 Table 3.18, p151). Daily inflow: West Intersection 96,427, Sapporo 94,134, East Intersection 88,149 veh/day.
   Existing delays are 149–192 s/veh, LOS F (Table 3.21, p169).
8. **Speeds:** Peace Ave cars averaged 25.4 km/h eastbound and 25.7 km/h westbound in 2007, down from 41–42 km/h in 1998 (masterplan p19).
   In 2019–21 GPS peak runs, route speeds were 7.2–18.4 km/h, with evening peaks often under 10 km/h (jica_2022 p144).
   The 2012 Narni St ↔ Sapporo segment took about 0.04 h in the morning and up to 0.34 h in the evening for 1.27 km (annex p191, medium confidence).
9. **Buses:** 98 routes, ~980 buses, 19 companies (2021). 28 routes use one stop on Peace Ave. The city centre has a 7 km bus priority lane that cars invade when congested (jica_2022 p122–123).
   In 2007 there were 1,725 buses. Each large bus carried 357 fare-paying passengers per day and minibuses 151 (masterplan p13).
10. **Trips:** 5.109 million trips/day in 2020 (model): 1.726 M private, 2.460 M public, 0.923 M walk; 3.41 trips/person/day (jica_2022 p195).
    In 2007: 3.373 M/day, 33.4% bus, 24.2% car, 9.2% taxi, 30.6% walk (masterplan p1).
11. **Fleet and population:** 604,818 registered vehicles in UB on 1 Oct 2020 (p105). Resident population was 1,499,140 in 2020 (NSO, p185).
12. **Signals:** 408 intersections, 154 signal-controlled, 88 controllable from the Traffic Control Center, 66 off-line (police) (p109).
    The only signal plan printed is an unnamed example: 120 s cycle, 5 phases (p152). Plate restriction has run since 22 Aug 2012: 2 last digits banned per weekday, 08:00–20:00 (p111).

## Conflicts between sources (and inside one source)

1. **Signalized intersections.** jica_2022 p109 says 154 of 408 intersections are signal-controlled. The summary table on p9 says "154 intersections of which (38%) are not signalized". 154/408 = 38%, so one of the two sentences is wrong. The body text (p109) is more detailed and is probably correct.
2. **Year of the "2019" counts.** jica_2022 says the Air Pollution Phase 3 counts and speeds are from summer/winter 2019 (p142–143). Tables 3.11/3.12 print the dates 17 and 21 September 2020 and 5 and 7 December 2021. We recorded `survey_year` as 2019 and flagged it.
3. **Peace Ave maximum 2019 volume.** The text gives 77,094 veh/day (p106). The map label reads 77,092 (p107).
4. **Congestion loss.** The summary (p16) gives 2,700 mil. Tg/day in 2019 and 7,500 by 2025. The body (p198) gives 270 million and 750 million Tg/day. They differ by a factor of 10; not extracted.
5. **2020 population.** jica_2022 uses 1,597,290 (p7, p114) but also gives 1,499,140 (NSO resident population, p185). Both are in `vehicles_and_population.csv`.
6. **East–west traffic, eastern UB.** The text says 210,000 veh/day; Table 4.14 sums to 221,000 (p202).
7. **Vehicle age.** The text says "22% are 7 to 8 years old". The figure says 7 to 9 years (p106).
8. **Signals in 2007.** The master plan text says 48 signalized intersections. The legend of Figure 6.12 gives 10 + 13 + 22 = 45 (masterplan p19–20).
9. **Intersection numbering.** Table 3.18 (p151) labels No.23 as "Nisekh rotary". In Table 3.16 (p149), No.23 is Chuluun ovoo (no data) and No.25 is Nisekh.
10. **Plate restriction digits.** p111 prints Thursday as "4, 6", but 6 is already Monday's digit. This is probably a typo for 9 (not confirmed).
11. **Peace Ave forecast PCU/day.** Different project sheets give different "without project" values for Peace Ave (66,400 to 154,700 PCU/day; pages 291–301). Each refers to an undefined section and year. Don't treat them as one number.
12. **Mode share definitions differ.** 2007: bus is 33.4% of all trips including walking (HIS). 2020: "public" is 48% of modelled trips. The categories differ (taxi, minibus, walk), so these are not a like-for-like trend.
13. **Bus lane wording.** Called a "bus priority lane" (cars turning right may enter, p205), "designated bus lane" (p75) and "exclusive lane" (proposal C1). It is the same partial lane on Peace Avenue.

## What we looked for but did not find

A government contact (UB City Traffic Control Center, Public Transport Department, UB Smart Card / U-Money, Police) would need to supply these:

- **Recent hourly, classified counts on Peace Avenue** (2019+). Only daily totals on a map (Figure 3.6) and peak-hour intersection totals without direction or turn split (Table 3.18) are published. The newest directional hourly counts we found are from **April 2012**.
- **Turning-movement counts at Peace Ave signals** (Sapporo, West, Post Office, East) by hour. Only IS-3 (Narni St, 2012) is published.
- **Signal timing plans** (cycle, phases, green splits, offsets) for Peace Avenue intersections. Only one unnamed example (120 s) is printed. The 2009 master plan said all signals were isolated fixed-time.
- **Peak hour factor / 15-minute profiles.** Not reported. They could be computed from the 2012 TC-7 15-minute sheets (annex pages 276–284, not extracted).
- **Vehicle occupancy** (persons per car / per bus) and **bus load factors.** Not found. jica_2022 p189 says occupancy surveys were not done because of COVID-19.
- **Bus frequency/headway and ridership on Peace Avenue**, route list per stop, dwell times. Not published. p123 says UB Smart Card data are not even shared with the city. No U-Money data appear in any of the documents.
- **Bus speeds on Peace Avenue** (only 2007 values for two other bus routes).
- **Peace Avenue geometry:** total length, lane widths, lanes per direction per segment, where the bus priority lane starts and ends, U-turn slot locations, and the complete list of intersections from west to east. Only partial information was found (see `peace_avenue_geometry.csv`, confidence low/medium for order).
- **Registered vehicles by year as numbers.** Only growth-rate labels are printed (Figure 3.3); the bar values are not labelled.
- **OD matrices.** The 2012 annex has a roadside OD survey (OD-7 = Peace Avenue, 30 Apr 2012, pages 177–181, and zone list pages 12–14). It was **not extracted**.

### Not extracted (data exists, a human could add it)
- IS-1 and IS-2 hourly turning movements: annex pages 50, 76, 96, 116 (only 16 h totals kept).
- 15-minute class counts for all stations: annex pages 25–48, 51–74, 77–114, 117–174, 208–309.
- Roadside OD survey summaries: annex pages 177–181.
- Segment speeds on maps around Sukhbaatar Square in Figures 3.45 and 3.46: jica_2022 pages 146–147. The road for each label isn't clear in the text layer, so this needs a careful read of the image.
- Route maps that identify which roads Routes 1–7 (Table 3.15) and Routes 1–3 (Table 3.13) follow: jica_2022 pages 144, 148–149, 155–161 (images only).
- Figure 3.6 count points not clearly on Peace Avenue: jica_2022 p107.
- North–south bridge volumes, Tables 4.15–4.16 (p203), except Peace Bridge.

## Self-check done
We re-opened the cited page for 26 randomly chosen rows across all seven files and compared the value. All 26 matched. Four hourly TC values were checked against the exact table row and column. Four class totals were checked against the class position in the `TOTAL` row. Four text-valued rows were confirmed by reading the sentence.
Figure-based values (Figure 3.3–3.6, master plan Tables 6.5 and 6.7, IS-3 diagram) were read from rendered page images.

## How to regenerate
The extraction scripts (`split.py`, `parse_annex.py`, `build.py`) were run outside the repository, in a scratch folder. They need `pdftotext` and Python 3. If you want them kept with the data, ask and they can be added under `tools/`.

## How these files were made

The scripts in `extraction_scripts/` are the ones that parsed the PDFs. They are kept
for transparency. They expect the PDFs in a local download folder (paths at the top of
each script), so edit those paths before rerunning them on your own computer.
