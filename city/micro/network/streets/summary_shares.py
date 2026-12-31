"""Sort explained turn-backs into: legitimate / planner's choice / artefact / unknown.

"Explained" only says which rule fits.  This asks a harder question: would a real driver do it?
  legitimate  the reason is something the map (OpenStreetMap) really shows, and the turn itself is made
              on a mapped road or a clearly allowed U-turn
  planner     only the old planning model's traffic times favour it: says why the planner chose it,
              NOT that a real driver would
  artefact    a fault of the map copy, of where trips start and end, or of the counting rule itself
  unknown     we cannot tell from the data

Usage: python3 summary_shares.py events.csv [missing_turns.csv]
"""
import collections
import csv
import sys

LEGAL_HOW = ("through a short link", "round other roads", "U-turn connection KEEP")


def group(row, missing):
    """Which of the four groups one turn-back belongs to."""
    cat, how = row["category"], row["how"]
    legal = how.startswith(LEGAL_HOW)
    if cat.startswith("not a turn-back"):
        return "artefact", "counting rule: a bend or slip-road loop"
    if cat.startswith("map error"):
        return "artefact", "map copy allows a banned move"
    if cat.startswith("trip "):
        return "artefact", "trip starts or ends on the wrong side"
    if cat.startswith("planner"):
        return "planner", "planner's traffic times"
    if "earlier crossroads" in cat:
        kind = missing.get((row["missed_from"], row["missed_to"]), "c")
        if kind.startswith("b"):
            return "artefact", "turn lost by the converter"
        if kind.startswith("a") and (legal or "banned" in cat):
            return "legitimate", "missing turn also missing in OpenStreetMap, mapped way back"
        return "unknown", "missing turn, but how the car turned round is not confirmed"
    if cat.startswith(("quickest way: legal", "quickest way: mapped link")):
        return "legitimate", "quickest way on a mapped road"
    if cat.startswith("forced by map"):
        return "unknown", "no / much longer other way in our map (not checked against OpenStreetMap)"
    if cat.startswith("re-routing"):
        return "unknown", "added by re-routing (says who added it, not whether a driver would)"
    return "unknown", "other or unexplained"


def main(argv=None):
    argv = argv or sys.argv[1:]
    with open(argv[0], encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = {}
    if len(argv) > 1:
        with open(argv[1], encoding="utf-8") as f:
            missing = {(r["from"], r["to"]): r["group"] for r in csv.DictReader(f)}
    total = collections.Counter()
    detail = collections.Counter()
    for row in rows:
        g, why = group(row, missing)
        total[g] += 1
        detail[g, why] += 1
    n = max(len(rows), 1)
    print(f"{len(rows)} turn-backs")
    for g in ("legitimate", "planner", "artefact", "unknown"):
        print(f"  {g:11s} {total[g]:6d}  {100 * total[g] / n:5.1f} %")
        for (gg, why), k in detail.most_common():
            if gg == g:
                print(f"        {k:6d}  {100 * k / n:5.1f} %  {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
