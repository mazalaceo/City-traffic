"""Turn a ubtrace recording into one web page that works offline.

Run:  python3 city/micro/viewer/make_page.py TRACE.json OUT.html

The page holds the whole recording inside it, so you can double-click it or send it to a phone.
To keep it small, the numbers are packed as binary, squeezed with gzip (like a zip file)
and written as base64 text. Nothing is rounded or thrown away.
"""
import array
import base64
import gzip
import html
import json
import math
import os
import re
import struct
import sys
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
COLUMNS = ["x", "y", "a", "v", "l", "s"]  # the six numbers recorded for each car at each step
MAX_PROBLEMS = 12


class TraceError(Exception):
    """The recording does not follow the ubtrace format."""


# ---------------------------------------------------------------- checking the input

def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def is_shape(value, at_least):
    return (isinstance(value, list) and len(value) >= at_least
            and all(isinstance(p, list) and len(p) >= 2 and is_number(p[0]) and is_number(p[1]) for p in value))


def check(trace):
    """Return a list of plain-language problems. An empty list means the file is fine."""
    bad = []
    if not isinstance(trace, dict) or trace.get("format") != "ubtrace":
        return ['this is not a ubtrace file: it needs "format": "ubtrace"']
    if trace.get("version") != 1:
        return [f'this page reads ubtrace version 1, but the file says version {trace.get("version")!r}']
    for key in ["meta", "lanes", "junctions", "crossings", "links", "phases", "vehicles"]:
        kind = dict if key == "meta" else list
        if not isinstance(trace.get(key), kind):
            bad.append(f'"{key}" is missing or is not a {"block {…}" if kind is dict else "list [...]"}')
    if bad:
        return bad

    meta = trace["meta"]
    if not (is_number(meta.get("step_s")) and meta["step_s"] > 0):
        bad.append('meta.step_s (seconds between recorded moments) must be a number above 0')
    if not (is_count(meta.get("n_steps")) and meta["n_steps"] > 0):
        bad.append('meta.n_steps (number of recorded moments) must be a whole number above 0')
    if not re.fullmatch(r"\d{1,2}:\d\d(:\d\d)?", str(meta.get("clock_start", ""))):
        bad.append('meta.clock_start must look like "08:00" or "08:00:30"')
    if not isinstance(meta.get("facts"), list):
        bad.append('meta.facts must be a list (it feeds the "What is real here?" panel)')
    else:
        for n, fact in enumerate(meta["facts"]):
            if not isinstance(fact, dict) or not fact.get("text"):
                bad.append(f'meta.facts[{n}] needs a "text"')
            elif fact.get("status") not in ("VERIFIED", "MAPPED", "REPORTED", "ASSUMED"):
                bad.append(f'meta.facts[{n}].status must be VERIFIED, MAPPED, REPORTED or ASSUMED, not {fact.get("status")!r}')
    n_steps = meta.get("n_steps") if is_count(meta.get("n_steps")) else 0
    if "diagnostic" in meta and not isinstance(meta["diagnostic"], bool):
        bad.append("meta.diagnostic must be true or false")
    if "warning" in meta and not isinstance(meta["warning"], str):
        bad.append("meta.warning must be text")
    if "share" in meta and not (is_number(meta["share"]) and 0 <= meta["share"] <= 1):
        bad.append("meta.share must be a fraction from 0 to 1")
    if "schedule_sha256" in meta or "rule" in meta:
        digest = meta.get("schedule_sha256")
        if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
            bad.append("meta.schedule_sha256 needs a full schedule fingerprint")
        if not isinstance(meta.get("rule"), str) or not meta["rule"].strip():
            bad.append("meta.rule needs the assumed rule")
        if not is_count(meta.get("seed")) or meta["seed"] >= 2**53 or not is_number(meta.get("t0")):
            bad.append("comparison needs meta.seed and meta.t0")
    if "waiting_outside" in meta:
        outside = meta["waiting_outside"]
        if not isinstance(outside, list) or len(outside) != n_steps or not all(map(is_count, outside)):
            bad.append("meta.waiting_outside needs one car count per step")
    jams = meta.get("jams", [])
    if not isinstance(jams, list):
        bad.append("meta.jams must be a list")
    else:
        # Compare recorded decimal times exactly, including the last sample.
        step = Decimal(str(meta["step_s"])) if is_number(meta.get("step_s")) else Decimal(0)
        end = (n_steps - 1) * step
        for i, event in enumerate(jams):
            if not (isinstance(event, dict) and all(is_number(event.get(k)) for k in ("second", "x", "y"))
                    and isinstance(event.get("reason"), str) and event["reason"].strip()):
                bad.append(f"meta.jams[{i}] needs second, x, y and a reason")
            elif not 0 <= Decimal(str(event["second"])) <= end:
                bad.append(f"meta.jams[{i}].second must be within the recording")

    lane_ids = set()
    for n, lane in enumerate(trace["lanes"]):
        name = lane.get("id", f"number {n}") if isinstance(lane, dict) else f"number {n}"
        if not isinstance(lane, dict) or not lane.get("id") or "edge" not in lane:
            bad.append(f'lane {name}: needs "id" and "edge"')
            continue
        if lane["id"] in lane_ids:
            bad.append(f'lane {name}: this id appears twice')
        lane_ids.add(lane["id"])
        if not is_count(lane.get("index")):
            bad.append(f'lane {name}: "index" must be a whole number (0 = the rightmost lane)')
        if not (is_number(lane.get("width")) and lane["width"] > 0):
            bad.append(f'lane {name}: "width" must be a number above 0')
        if not is_shape(lane.get("shape"), 2):
            bad.append(f'lane {name}: "shape" must be a list of at least two [x, y] points')

    for key, needs in [("junctions", 3), ("crossings", 2)]:
        for n, item in enumerate(trace[key]):
            if not isinstance(item, dict) or not is_shape(item.get("shape"), needs if key == "crossings" else 1):
                bad.append(f'{key}[{n}]: needs a "shape" made of [x, y] points')
            elif key == "crossings" and not is_number(item.get("width")):
                bad.append(f'crossings[{n}]: needs a "width"')

    biggest_link = -1
    for n, link in enumerate(trace["links"]):
        if not isinstance(link, dict):
            bad.append(f'links[{n}] is not a block')
            continue
        if not is_count(link.get("i")):
            bad.append(f'links[{n}]: "i" (the signal link number) must be a whole number')
        else:
            biggest_link = max(biggest_link, link["i"])
        for end in ("from", "to"):
            if link.get(end) not in lane_ids:
                bad.append(f'links[{n}]: "{end}" names the lane {link.get(end)!r}, which is not in "lanes"')
        if not (is_number(link.get("x")) and is_number(link.get("y"))):
            bad.append(f'links[{n}]: needs "x" and "y" (where the stop line is)')
        if not isinstance(link.get("dir"), str):
            bad.append(f'links[{n}]: needs "dir" (s, l, r, t, L or R)')

    before = -1
    for n, row in enumerate(trace["phases"]):
        if not (isinstance(row, list) and len(row) == 2 and is_count(row[0]) and isinstance(row[1], str)):
            bad.append(f'phases[{n}] must be [step number, "GGrr..."]')
            continue
        if row[0] <= before:
            bad.append(f'phases[{n}]: step numbers must go up ({row[0]} comes after {before})')
        before = row[0]
        if len(row[1]) <= biggest_link:
            bad.append(f'phases[{n}]: the light string has {len(row[1])} letters but link number '
                       f'{biggest_link} needs at least {biggest_link + 1}')

    seen = set()
    for n, car in enumerate(trace["vehicles"]):
        if len(bad) > MAX_PROBLEMS:
            break
        if not isinstance(car, dict) or not car.get("id"):
            bad.append(f'vehicles[{n}] needs an "id"')
            continue
        name = f'vehicle {car["id"]!r}'
        if car["id"] in seen:
            bad.append(f'{name}: this id appears twice')
        seen.add(car["id"])
        for key in ("length", "width"):
            if not (is_number(car.get(key)) and car[key] > 0):
                bad.append(f'{name}: "{key}" must be a number of metres above 0')
        if not is_count(car.get("start")):
            bad.append(f'{name}: "start" must be a step number')
            continue
        if "initial_stand_s" in car:
            elapsed = car["initial_stand_s"]
            if not is_number(elapsed) or elapsed < 0 or (elapsed and car["start"] != 0):
                bad.append(f"{name}: initial_stand_s needs elapsed seconds at the start of the clip")
        missing = [c for c in COLUMNS if not isinstance(car.get(c), list)]
        if missing:
            bad.append(f'{name}: list "{missing[0]}" is missing')
            continue
        size = len(car["x"])
        uneven = [c for c in COLUMNS if len(car[c]) != size]
        if size == 0:
            bad.append(f'{name}: has no recorded positions')
        elif uneven:
            bad.append(f'{name}: list "{uneven[0]}" has {len(car[uneven[0]])} numbers but "x" has {size}')
        elif car["start"] + size > n_steps > 0:
            bad.append(f'{name}: goes on past the last step (meta.n_steps = {n_steps})')
        for c in COLUMNS:
            if not all(is_number(value) for value in car[c]):
                bad.append(f'{name}: list "{c}" holds something that is not a number')
                break
        else:
            if car.get("initial_stand_s") and car["v"] and car["v"][0] >= 5:
                bad.append(f"{name}: initial_stand_s cannot carry a stop into a moving sample")
            if not all(is_count(value) and value < len(trace["lanes"]) for value in car["l"]):
                bad.append(f'{name}: list "l" must hold positions in "lanes" (0 to {len(trace["lanes"]) - 1})')
            if not all(is_count(value) for value in car["s"]):
                bad.append(f'{name}: list "s" (signal bits) must hold whole numbers of 0 or more')
    return bad


# ---------------------------------------------------------------- packing

def choose_scale(values):
    """Find 1, 10, 100 or 1000 so that value*scale is a whole number that gives back the exact value."""
    for scale in (1, 10, 100, 1000):
        if all(abs(v) * scale < 2**30 and round(v * scale) / scale == v for v in values):
            return scale
    return 0  # 0 means: keep them as full decimal numbers


def pad(data):
    return data + b"\0" * (-len(data) % 8)


def pack(trace):
    """Recording -> gzip bytes: a header (ordinary JSON) followed by the car numbers as binary."""
    cars = trace["vehicles"]
    head = {key: value for key, value in trace.items() if key != "vehicles"}
    head["vehicles"] = [{k: v for k, v in car.items() if k not in COLUMNS} | {"n": len(car["x"])}
                        for car in cars]
    head["columns"] = []
    blocks = []
    for name in COLUMNS:
        values = [v for car in cars for v in car[name]]
        scale = choose_scale(values)
        head["columns"].append({"name": name, "scale": scale})
        if scale:
            numbers = array.array("i")  # 4-byte whole numbers
            for car in cars:
                last = 0
                for v in car[name]:  # store the change since the step before: small numbers pack well
                    whole = round(v * scale)
                    numbers.append(whole - last)
                    last = whole
        else:
            numbers = array.array("d", values)  # 8-byte decimals
        if sys.byteorder == "big":
            numbers.byteswap()
        blocks.append(pad(numbers.tobytes()))
    text = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    raw = pad(struct.pack("<I", len(text)) + text) + b"".join(blocks)
    return gzip.compress(raw, 9, mtime=0)


def unpack(packed):
    """The reverse of pack(). The page does the same in JavaScript; the tests use this one."""
    raw = gzip.decompress(packed)
    size = struct.unpack_from("<I", raw)[0]
    head = json.loads(raw[4:4 + size].decode("utf-8"))
    at = (4 + size + 7) // 8 * 8
    total = sum(car["n"] for car in head["vehicles"])
    for column in head.pop("columns"):
        numbers = array.array("i" if column["scale"] else "d")
        length = total * numbers.itemsize
        numbers.frombytes(raw[at:at + length])
        if sys.byteorder == "big":
            numbers.byteswap()
        at += (length + 7) // 8 * 8
        k = 0
        for car in head["vehicles"]:
            out, last = [], 0
            for _ in range(car["n"]):
                if column["scale"]:
                    last += numbers[k]
                    # Lane indices and signal bits must stay whole numbers.
                    out.append(last if column["scale"] == 1 else last / column["scale"])
                else:
                    out.append(numbers[k])
                k += 1
            car[column["name"]] = out
    for car in head["vehicles"]:
        del car["n"]
    return head


# ---------------------------------------------------------------- building the page

def read_text(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def checked_data(trace):
    problems = check(trace)
    if problems:
        more = "" if len(problems) <= MAX_PROBLEMS else "\n  ... and more"
        raise TraceError("\n  " + "\n  ".join(problems[:MAX_PROBLEMS]) + more)
    return base64.b64encode(pack(trace)).decode("ascii")


def build_page(trace):
    data = checked_data(trace)
    return render(str(trace["meta"].get("title") or "Traffic recording"), data)


def render(title, data):
    """The shared viewer loads its data on demand. Standalone pages include it."""
    parts = {
        "TITLE": html.escape(title),
        "INFLATE": read_text("inflate.js"),
        "VIEWER": read_text("compare.js") + "\n" + read_text("viewer.js"),
        "DATA": data,
    }
    # one pass, so text inside one part can never be mistaken for another placeholder
    return re.sub(r"\{\{(TITLE|INFLATE|VIEWER|DATA)\}\}", lambda m: parts[m.group(1)], read_text("template.html"))


def main(argv):
    if len(argv) != 3:
        print("use: python3 make_page.py TRACE.json OUT.html")
        return 2
    source, target = argv[1], argv[2]
    try:
        with open(source, encoding="utf-8") as f:
            trace = json.load(f)
        page = build_page(trace)
    except FileNotFoundError:
        print(f"cannot find the recording: {source}")
        return 1
    except json.JSONDecodeError as e:
        print(f"{source} is not valid JSON (line {e.lineno}, column {e.colno}): {e.msg}")
        return 1
    except TraceError as e:
        print(f"{source} has problems:{e}")
        return 1
    with open(target, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"wrote {target}: {len(page.encode('utf-8')) / 1e6:.2f} MB from "
          f"{os.path.getsize(source) / 1e6:.2f} MB, {len(trace['vehicles'])} cars, "
          f"{trace['meta']['n_steps']} steps")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
