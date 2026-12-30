"""
Download official statistics straight from Mongolia's National Statistics Office
(https://data.1212.mn, open web API). No account and no permission needed.

Saves one tidy CSV per table in city/data/: only Ulaanbaatar and its districts.
"""
import csv
import json
import pathlib
import urllib.parse
import urllib.request

BASE = "https://data.1212.mn/api/v1/en/NSO/"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data"
TABLES = {
    "nso_vehicles_inspected_by_district": "Industry, service/Transportation/DT_NSO_1200_013V1.px",
    "nso_vehicles_registered": "Industry, service/Transportation/DT_NSO_1200_013V3.px",
    "nso_population_khoroo": "Population, household/1_Population, household/DT_NSO_0300_002V4.px",
}


def call(url, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8-sig"))


for name, path in TABLES.items():
    url = BASE + urllib.parse.quote(path)
    variables = call(url)["variables"]
    query = []
    for v in variables:
        pairs = list(zip(v["values"], v["valueTexts"]))
        if v["code"].lower() == "region" or v["text"].lower() == "region":
            # region codes that start with 511 are Ulaanbaatar and everything inside it
            pick = [c for c, t in pairs if c.startswith("511") or "ulaanbaatar" in t.lower()]
        elif "year" in v["text"].lower():
            pick = [c for c, t in sorted(pairs, key=lambda p: p[1])[-6:]]     # the six newest years
        else:
            pick = [c for c, t in pairs]
        query.append({"code": v["code"], "selection": {"filter": "item", "values": pick}})
    data = call(url, {"query": query, "response": {"format": "json-stat2"}})
    dims = data["id"]
    cats = [sorted(data["dimension"][d]["category"]["index"].items(), key=lambda kv: kv[1])
            if isinstance(data["dimension"][d]["category"]["index"], dict)
            else [(c, i) for i, c in enumerate(data["dimension"][d]["category"]["index"])] for d in dims]
    labels = [data["dimension"][d]["category"]["label"] for d in dims]
    rows, n = [], 0
    def walk(depth, sofar):
        global n
        if depth == len(dims):
            v = data["value"][n] if isinstance(data["value"], list) else data["value"].get(str(n))
            if v is not None:
                rows.append(sofar + [v])
            n += 1
            return
        for code, _ in cats[depth]:
            walk(depth + 1, sofar + [code, labels[depth][code].strip()])
    walk(0, [])
    with open(OUT / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([x for d in dims for x in (d + "_code", d)] + ["value"])
        w.writerows(rows)
    print(name, len(rows), "rows")
