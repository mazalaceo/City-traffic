"""Traffic-light checks and repair.

A light shows one letter per link: 'G' = go, you have priority; 'g' = go, but give way to others;
'y' = yellow; 'r' = red.  SUMO does NOT make a 'G' car give way to anybody, so two conflicting 'G's
drive into each other.

    python3 signals.py check NET                     list the faults of every light
    python3 signals.py fix NET OUT [--tl ID ...]     write a corrected COPY (only 'G' -> 'g' changes)
"""
import argparse
import collections
import gzip
import itertools
import os
import re
import sys

from netfile import Net, open_text

GREEN = "Gg"
# letters that let a car go (s = stop then turn, o/O = light switched off)
PERMITTED = "GgsoO"


class SignalConflict(Exception):
    """Two movements were put in one phase although the street cannot give them green together."""


def _as_net(net):
    return net if isinstance(net, Net) else Net(net)


def _crossing_straights(net, a, b):
    """Two straight-ahead streams from different roads to different roads whose paths really cross."""
    return (a["dir"] == "s" and b["dir"] == "s" and not a["crossing"] and not b["crossing"]
            and a["frm"] != b["frm"] and a["to"] != b["to"] and net.foes(a, b) and net.paths_touch(a, b))


def _turning_left(k):
    return k["dir"] in ("l", "L", "t")


def _name(k):
    return f'{k["li"]} ({k["from_lane"]} -> {k["to_lane"]})'


def find_conflicts(net):
    """All faults of all lights.  Takes a path or a Net.  Returns a list of dicts."""
    net = _as_net(net)
    found = []

    controllers = {k["tl"] for k in net.links if k["tl"]}
    for tl in sorted(controllers - {p["tl"] for p in net.programs}):
        found.append(dict(severity="error", kind="missing-program", tl=tl, program=None, phase=None,
                          links=sorted({k["li"] for k in net.links_of(tl)}),
                          reason="controlled links have no program in this net, include any external plan"))
    for prog in net.programs:
        tl, phases = prog["tl"], prog["phases"]
        links = net.links_of(tl)
        if not links:
            continue
        n_links = max(max(k["li"], k["li2"]) for k in links) + 1

        def add(severity, kind, phase, lis, reason):
            found.append(dict(severity=severity, kind=kind, tl=tl, program=prog["program"], phase=phase,
                              links=sorted(set(lis)), reason=reason))

        # (6) every state string must have one letter per link
        for p, ph in enumerate(phases):
            if len(ph["state"]) < n_links:
                add("error", "state-length", p, [], f'state has {len(ph["state"])} letters but the light has '
                    f"{n_links} links; SUMO cannot run this")
            elif len(ph["state"]) > n_links:
                add("warning", "state-length", p, [], f'state has {len(ph["state"])} letters but only '
                    f"{n_links} links exist; the extra letters do nothing")

        def letter(state, k):
            return state[k["li"]] if 0 <= k["li"] < len(state) else "?"

        unchecked = [k for k in links if k["request"] is None]
        if unchecked:
            add("warning", "not-checked", None, [k["li"] for k in unchecked],
                "these links have no internal lane, so crossing paths could not be checked")

        for p, ph in enumerate(phases):
            state = ph["state"]
            green = [k for k in links if letter(state, k) in GREEN]

            # (1) two priority greens into the same lane
            same = collections.defaultdict(list)
            for k in green:
                if letter(state, k) == "G" and not k["crossing"]:
                    same[k["to_lane"]].append(k)
            merged = set()
            for lane, ks in same.items():
                if len({k["from_lane"] for k in ks}) > 1:
                    add("error", "same-lane", p, [k["li"] for k in ks],
                        f"{len(ks)} priority greens drive into lane {lane}; neither is told to give way")
                    merged |= {frozenset((id(a), id(b))) for a, b in itertools.combinations(ks, 2)}

            # pairs the junction calls conflicting
            for a, b in itertools.combinations(green, 2):
                if not net.foes(a, b) or frozenset((id(a), id(b))) in merged:
                    continue
                la, lb = letter(state, a), letter(state, b)
                pair = [a["li"], b["li"]]
                apart = "" if net.paths_touch(a, b) else " (their drawn paths stay apart, so cars may not meet)"
                straights = _crossing_straights(net, a, b)
                if la == "G" and lb == "G":
                    # (2) both have priority
                    who = [_name(x) for x, y in ((a, b), (b, a)) if net.yields(x, y)]
                    should = f"; {who[0]} should give way" if who else "; the junction names nobody to give way"
                    if straights:
                        add("error", "crossing-straights", p, pair,
                            f"two straight streams that cross both have priority green: {_name(a)} and {_name(b)}")
                        continue
                    soft, note = bool(apart), apart
                    if _turning_left(a) and _turning_left(b) and a["frm"] != b["frm"]:
                        soft, note = True, note + " (opposite left turns usually pass each other; "\
                                                 "SUMO's own light builder does this too)"
                    what = "merge into the same road" if a["to"] == b["to"] else "cross"
                    add("warning" if soft else "error", "both-priority", p, pair,
                        f"{_name(a)} and {_name(b)} {what} and both have priority green{should}{note}")
                    continue
                if straights:
                    add("warning", "crossing-straights", p, pair,
                        f"two straight streams that cross are green together: {_name(a)} and {_name(b)}; "
                        "SUMO makes one wait, a street plan would not normally show both")
                # (3) priority given to the one who must give way
                for x, y, lx, ly in ((a, b, la, lb), (b, a, lb, la)):
                    if lx == "G" and ly == "g" and net.yields(x, y):
                        if net.yields(y, x):
                            add("info", "wrong-priority", p, pair,
                                f"{_name(x)} and {_name(y)} must give way to each other; only one does")
                        else:
                            add("warning" if apart else "error", "wrong-priority", p, pair,
                                f"{_name(x)} must give way to {_name(y)} but has priority green, "
                                f"so neither gives way{apart}")

        # (4) links that are never green
        for li in sorted({k["li"] for k in links}):
            if not any(li < len(ph["state"]) and ph["state"][li] in PERMITTED for ph in phases):
                ks = [k for k in links if k["li"] == li]
                add("error", "never-green", None, [li],
                    f"link {_name(ks[0])} is never green, so cars that need it wait for ever")

        # (5) green straight to red
        for p, ph in enumerate(phases):
            for q in ph["next"] or [(p + 1) % len(phases)]:
                bad = [k["li"] for k in links if not k["crossing"] and k["li"] < len(ph["state"])
                       and k["li"] < len(phases[q]["state"]) and ph["state"][k["li"]] in GREEN
                       and phases[q]["state"][k["li"]] == "r"]
                if bad:
                    add("warning", "no-yellow", p, bad,
                        f"these links jump from green to red (phase {p} to {q}) with no yellow; "
                        "cars must brake very hard")
    return found


def _allowed_links(net, tl, allowed):
    """`allowed` holds link indices and/or (from_edge, to_edge) pairs."""
    links = net.links_of(tl)
    chosen = []
    for item in allowed:
        if isinstance(item, int):
            hit = [k for k in links if k["li"] == item]
        else:
            hit = [k for k in links if (k["frm"], k["to"]) == tuple(item)]
        if not hit:
            raise ValueError(f"light {tl} has no movement {item}")
        chosen += hit
    return chosen


def _must_yield(net, a, others):
    """Is there another green link that `a` has to give way to?  Raises SignalConflict if impossible."""
    result = False
    for b in others:
        if a is b or a["li"] == b["li"]:
            continue
        same_lane = a["to_lane"] == b["to_lane"] and a["from_lane"] != b["from_lane"]
        if not (net.foes(a, b) or same_lane):
            continue
        if _crossing_straights(net, a, b):
            raise SignalConflict(f"crossing straight streams cannot be green together: {_name(a)} and {_name(b)}")
        if net.yields(a, b):
            result = True
        elif not net.yields(b, a):
            raise SignalConflict(f"the junction rules name nobody to give way between {_name(a)} and {_name(b)}")
    return result


def build_state(net, tl, allowed, length=None):
    """State string for one phase: 'r', or 'G' for priority, or 'g' for exactly the links that must yield."""
    net = _as_net(net)
    chosen = _allowed_links(net, tl, allowed)
    n = length or max(max(k["li"], k["li2"]) for k in net.links_of(tl)) + 1
    state = ["r"] * n
    for a in chosen:
        if _must_yield(net, a, chosen):
            state[a["li"]] = "g"
        elif state[a["li"]] != "g":
            state[a["li"]] = "G"
    return "".join(state)


def safe_priorities(net, states):
    """states = {light id: [set of allowed movements, one per phase]} -> {light id: [state strings]}."""
    net = _as_net(net)
    return {tl: [build_state(net, tl, allowed) for allowed in phases] for tl, phases in states.items()}


def downgrade_state(net, tl, state, groups):
    """In each group of link numbers, turn 'G' into 'g' on the link that must give way.  Nothing else changes."""
    links = net.links_of(tl)
    out = list(state)
    for group in groups:
        members = [k for k in links if k["li"] in group]
        for a in members:
            if state[a["li"]] == "G" and _must_yield(net, a, members):
                out[a["li"]] = "g"
    return "".join(out)


FIXABLE = ("same-lane", "both-priority", "wrong-priority", "crossing-straights")


def fix_network(net_in, net_out, tls=None):
    """Write a copy of net_in with safe priorities.  Only the state="..." texts of the chosen lights change.

    Only the links named in an "error" finding are touched (warnings are left as they are).
    tls = light ids to repair; default: every light that has such an error.
    A light with a conflict that no 'g' can solve is left as it is and listed under "refused".
    """
    if os.path.abspath(str(net_in)) == os.path.abspath(str(net_out)):
        raise ValueError("write the repair to a NEW file; the original is never edited")
    net = Net(net_in)
    errors = [f for f in find_conflicts(net) if f["severity"] == "error" and f["kind"] in FIXABLE]
    if tls is None:
        tls = sorted({f["tl"] for f in errors})
    new, refused, changes = {}, {}, []
    for prog in net.programs:
        tl, program = prog["tl"], prog["program"]
        if tl not in tls:
            continue
        try:
            states = [downgrade_state(net, tl, ph["state"], [f["links"] for f in errors
                      if (f["tl"], f["program"], f["phase"]) == (tl, program, p)])
                      for p, ph in enumerate(prog["phases"])]
        except SignalConflict as why:
            refused[tl] = str(why)
            continue
        new[(tl, program)] = states
        for p, (ph, s) in enumerate(zip(prog["phases"], states)):
            if ph["state"] != s:
                changes.append(dict(tl=tl, program=program, phase=p, before=ph["state"], after=s))

    with open_text(net_in) as f:
        text = f.read()

    def rewrite(block):
        head = block.group(0).split(">", 1)[0]
        key = (re.search(r'\bid="([^"]*)"', head).group(1), re.search(r'\bprogramID="([^"]*)"', head).group(1))
        if key not in new:
            return block.group(0)
        states = iter(new[key])
        return re.sub(r'(<phase\b[^>]*?\bstate=")[^"]*(")',
                      lambda m: m.group(1) + next(states) + m.group(2), block.group(0))

    text = re.sub(r"<tlLogic\b[^>]*>.*?</tlLogic>", rewrite, text, flags=re.S)
    opener = gzip.open if str(net_out).endswith(".gz") else open
    with opener(net_out, "wt", encoding="utf-8") as f:
        f.write(text)
    return dict(changes=changes, refused=refused)


def describe(f):
    return (f'[{f["severity"]}] {f["kind"]} light {f["tl"]} program {f["program"]} phase {f["phase"]} '
            f'links {f["links"]}: {f["reason"]}')


def summary_lines(found, limit=None):
    """Plain-text report of find_conflicts results: a count of each kind, then the first `limit` faults."""
    count = collections.Counter((f["severity"], f["kind"]) for f in found)
    lines = [f"{sev:8s} {kind:20s} {n}" for (sev, kind), n in sorted(count.items())]
    return lines + ["  " + describe(f) for f in found[:limit]]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check or repair traffic-light priorities")
    ap.add_argument("what", choices=["check", "fix"])
    ap.add_argument("net")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--tl", action="append", help="repair only this light (can be repeated)")
    ap.add_argument("--list", type=int, default=20, help="how many faults to print")
    args = ap.parse_args(argv)
    if args.what == "check":
        found = find_conflicts(args.net)
        print("\n".join(summary_lines(found, args.list)) or "no faults found")
        return 1 if any(f["severity"] == "error" for f in found) else 0
    if not args.out:
        ap.error("fix needs an output file")
    result = fix_network(args.net, args.out, args.tl)
    for c in result["changes"]:
        print(f'light {c["tl"]} program {c["program"]} phase {c["phase"]}\n  before {c["before"]}\n  after  {c["after"]}')
    for tl, why in result["refused"].items():
        print(f"REFUSED {tl}: {why}")
    print(f'{len(result["changes"])} states changed, {len(result["refused"])} lights refused')
    return 1 if result["refused"] else 0


if __name__ == "__main__":
    sys.exit(main())
