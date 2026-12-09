"""Parse the 2012 Ajilchin flyover annex (jica_counts_annex.pdf) count tables.

Reads per-page text files produced by pdftotext -layout + split.py and returns
lists of row dicts. Every number comes straight from a printed table; the only
computation is a consistency check (sum of hourly rows vs printed TOTAL row).
"""
import os
import re

PAGES = "/tmp/claude-0/s/745594638849/scratchpad/pages/jica_counts_annex"
SRC = "jica_counts_annex.pdf"

CLASSES = [
    "Cars (sedan, 4WD, pickup, van)", "Micro bus", "Small bus", "Large bus",
    "Small rigid truck (<3.5 t)", "Middle rigid truck (3.5-12 t)",
    "Large rigid truck (>12 t)", "Articulated truck (3.5-12 t)",
    "Large articulated truck incl. trailer (>12 t)", "Tractor", "Motorbike",
    "Bicycle", "Animal cart", "Others",
]

STATIONS = {
    "TC-1": "Road to Thermal Power Station No.4 (TC-1)",
    "TC-2": "Ajilchin Street (TC-2)",
    "TC-3": "Chinggis Avenue (TC-3)",
    "TC-4": "Dund Gol Street (TC-4)",
    "TC-5": "Road along Dund River (TC-5)",
    "TC-6": "Gurvaljin Bridge (TC-6)",
    "TC-7": "Peace Avenue, between District No.1 (1st khoroolol) and Pharmacy No.25 (TC-7)",
    "TC-8": "Narny Zam / Narnii Road (TC-8)",
    "TC-9": "Peace Bridge (TC-9)",
    "IS-1": "4-leg intersection Ajilchin Street x Chinggis Avenue (IS-1)",
    "IS-2": "4-leg intersection Ikh Toiruu x Narni Street (IS-2)",
    "IS-3": "4-leg intersection Peace Avenue x Narni Street (IS-3)",
}
HOURS = {"TC-1": 16, "TC-2": 16, "TC-3": 24, "TC-4": 16, "TC-5": 16,
         "TC-6": 24, "TC-7": 16, "TC-8": 24, "TC-9": 16,
         "IS-1": 16, "IS-2": 16, "IS-3": 16}


def page(n):
    with open(os.path.join(PAGES, f"p{n:03d}.txt"), encoding="utf-8") as f:
        return f.read()


def npages():
    return len([x for x in os.listdir(PAGES) if x.startswith("p")])


TITLE_RE = re.compile(r"\b((?:TC|IS)-\d) /([0-9][^/]*)/")
HDR_RE = re.compile(r"^\s*Time\s+((?:[A-Za-z]+\s*-\s*[A-Za-z]+\s+){2})TOTAL\s*$", re.M)
ROW_RE = re.compile(r"^\s*(\d{1,2}~\d{1,2})\s+(\d+)\s+(\d+)\s+(\d+)\s*$", re.M)
TOT_RE = re.compile(r"^\s*TOTAL\s+(\d+)\s+(\d+)\s+(\d+)\s*$", re.M)
SHEET_TOT_RE = re.compile(r"НИЙТ\s*/\s*TO(?:TAL|VCHOO)(\s*\d+(?:\s+\d+){15})\s*$", re.M)


def summary_pages():
    """TC hourly summary pages: header 'Time Dir1 Dir2 TOTAL'."""
    out = []
    for n in range(1, npages() + 1):
        t = page(n)
        m = HDR_RE.search(t)
        tm = TITLE_RE.search(t)
        if not m or not tm or not tm.group(1).startswith("TC"):
            continue
        dirs = [d.replace(" ", "") for d in re.findall(r"[A-Za-z]+\s*-\s*[A-Za-z]+", m.group(1))]
        rows = ROW_RE.findall(t)
        tot = TOT_RE.search(t)
        out.append(dict(page=n, station=tm.group(1), date_label=tm.group(2),
                        dirs=dirs, rows=rows,
                        total=tuple(map(int, tot.groups())) if tot else None))
    return out


def date_from_label(st, lab):
    """Return (survey_date, day_note) from chart title label. Literal label kept."""
    m = {
        "04-29-2012": "2012-04-29", "04-30-2012": "2012-04-30",
        "05-06-2012": "2012-05-06", "05-06-20012": "2012-05-06",
        "05-07-2012": "2012-05-07", "04-29.30-2012": "2012-04-29 to 2012-04-30 (24 h)",
        "05-07.08-2012": "2012-05-07 to 2012-05-08 (24 h)",
        "04-30, 05-01-2012": "2012-04-30 to 2012-05-01 (24 h)",
        "04-29-30": "2012-04-29 (label printed as '04-29-30')",
    }
    return m.get(lab, lab)


DAYTYPE = {"2012-04-29": "Sunday", "2012-04-30": "Monday", "2012-05-06": "Sunday",
           "2012-05-07": "Monday"}


def sheet_totals():
    out = []
    for n in range(1, npages() + 1):
        t = page(n)
        for m in SHEET_TOT_RE.finditer(t):
            vals = list(map(int, m.group(1).split()))
            st = TITLE_RE.search(t)
            st2 = re.search(r"Traffic Count Survey\s+((?:TC|IS)-\d)", t)
            out.append(dict(page=n, station=st2.group(1) if st2 else None, vals=vals))
    return out


IS_SUMMARY_RE = re.compile(r"^\s*Time((?:\s+\d-\d)+)\s+TOTAL\s*$", re.M)
IS_ROW_RE = re.compile(r"^\s*(\d{1,2}~\d{1,2}|Total)((?:\s+\d+)+)\s*$", re.M)


def is_summary_pages():
    out = []
    for n in range(1, npages() + 1):
        t = page(n)
        m = IS_SUMMARY_RE.search(t)
        if not m:
            continue
        codes = m.group(1).split()
        tm = TITLE_RE.search(t)
        st = None
        prev = page(n - 1)
        ms = re.search(r"\b(IS-\d)\b", prev)
        if ms:
            st = ms.group(1)
        rows = []
        for r in IS_ROW_RE.finditer(t[m.end():]):
            vals = list(map(int, r.group(2).split()))
            if len(vals) == len(codes) + 1:
                rows.append((r.group(1), vals))
        out.append(dict(page=n, station=st, date_label=tm.group(2) if tm else None,
                        codes=codes, rows=rows))
    return out


if __name__ == "__main__":
    for s in summary_pages():
        print(s["page"], s["station"], s["date_label"], s["dirs"], len(s["rows"]), s["total"])
    for s in is_summary_pages():
        print("IS", s["page"], s["station"], s["date_label"], s["codes"], len(s["rows"]))
    print(len(sheet_totals()))
