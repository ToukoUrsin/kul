"""Two independent transcriptions (A, B) of each scanned page -> answer key. Each was made by a separate AI agent pass
(Claude) reading enlarged crops of the page image, without OCR and without seeing Kul's output.
A cell is a label when both transcriptions agree; a row is kept when every number agrees in A and B and the
row's own printed arithmetic holds (as a check on the transcription, not on any model). Text cells (village names)
and blank cells are kept but not scored. Writes data/scans/index.json for eval/run.py."""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kul.check import discover_row_equations, row_failures
from kul.read import to_int

import re


def load(path):
    rows = [[c.strip() for c in r] for r in csv.reader(open(path)) if r]
    # "1–खमतराई" style first cells: split the serial from the name
    for r in rows:
        m = re.match(r"^(\d+)\s*[-–—]\s*(\D.*)$", r[0])
        if m:
            r[0:1] = [m.group(1), m.group(2)]
    n = max(len(r) for r in rows) if rows else 0
    rows = [r + [""] * (n - len(r)) for r in rows]
    # drop columns that are blank in every row (some transcriptions keep empty printed columns, some do not)
    keep = [j for j in range(n) if any(r[j] not in ("", "-") for r in rows)]
    rows = [[r[j] for j in keep] for r in rows]
    return {r[0].lstrip("0") or "0": r for r in rows}


base = sys.argv[1]
idx = {p["id"]: p for p in json.load(open(os.path.join(base, "index_unlabelled.json")))}
pages = json.load(open(os.path.join(base, "index_test_pages.json")))
out, report, inconsistent = [], [], []
for pid in pages:
    fa, fb = (os.path.join(base, "labels", x, pid + ".csv") for x in "AB")
    if not (os.path.exists(fa) and os.path.exists(fb)):
        report.append((pid, "missing")); continue
    A = load(fa); B = load(fb)
    agreed, keep = [], []
    for k, ra in A.items():
        rb = B.get(k)
        if not rb or len(ra) != len(rb):
            continue
        nums_a = [to_int(x) for x in ra]; nums_b = [to_int(x) for x in rb]
        if nums_a != nums_b:
            continue
        agreed.append((k, ra, nums_a))
    eqs = discover_row_equations([n for _, _, n in agreed], min_share=0.6)
    for k, ra, n in agreed:
        if eqs and not row_failures(n, eqs):
            keep.append({"serial": k, "cells": [x for x in ra[1:]]})
        elif eqs and all(x is not None for x in n[1:] if x is not None):
            inconsistent.append({"page": pid, "serial": k, "cells": ra[1:], "fails": row_failures(n, eqs)})
    p = dict(idx[pid]); p["truth_rows"] = keep; p["label_equations"] = eqs
    p["rows_A"], p["rows_B"], p["rows_agreed"] = len(A), len(B), len(agreed)
    out.append(p)
    report.append((pid, len(A), len(B), len(agreed), len(keep), eqs))
json.dump(out, open(os.path.join(base, "index.json"), "w"), indent=1, ensure_ascii=False)
json.dump(inconsistent, open(os.path.join(base, "sheet_inconsistencies.json"), "w"), indent=1, ensure_ascii=False)
print("rows both transcriptions read the same way but whose printed sums do not close:", [(i["page"], i["serial"]) for i in inconsistent])
for r in report: print(*r)
print("pages", len(out), "rows kept", sum(len(p["truth_rows"]) for p in out))
