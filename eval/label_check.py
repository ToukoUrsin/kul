"""How much does the answer key's own arithmetic filter matter? Re-score Kul with a looser key: every row on which the
two transcriptions agree, whether or not the row's printed sums close (those rows were left out of the main key).
Uses the stored reads; no GPU. Prints JSON that make_numbers.py stores in numbers.json."""
import csv, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from eval.score import policies, score_page
from kul.decide import TAU
from kul.read import to_int


def load(path):   # same reading of a transcription as data/reconcile_labels.py
    rows = [[c.strip() for c in r] for r in csv.reader(open(path)) if r]
    for r in rows:
        m = re.match(r"^(\d+)\s*[-–—]\s*(\D.*)$", r[0])
        if m: r[0:1] = [m.group(1), m.group(2)]
    n = max(len(r) for r in rows) if rows else 0
    rows = [r + [""] * (n - len(r)) for r in rows]
    keep = [j for j in range(n) if any(r[j] not in ("", "-") for r in rows)]
    rows = [[r[j] for j in keep] for r in rows]
    return {r[0].lstrip("0") or "0": r for r in rows}


out = {}
for key, labels, reads in (("heldout3", "heldout3", "heldout3"), ("heldout2_v3", "heldout2", "heldout2_v3"), ("heldout1_v3", "heldout", "heldout1_v3")):
    ld = os.path.join(ROOT, "eval", "labels", labels); rd = os.path.join(ROOT, "eval", "reads", reads)
    if not (os.path.isdir(ld) and os.path.isdir(rd)): continue
    tot = {"cells": 0, "accepted": 0, "wrong": 0, "rows_main_key": 0, "rows_loose_key": 0}
    for f in sorted(os.listdir(rd)):
        pid = f[:-5]; fa, fb = os.path.join(ld, "A", pid + ".csv"), os.path.join(ld, "B", pid + ".csv")
        if not (os.path.exists(fa) and os.path.exists(fb)): continue
        A, B = load(fa), load(fb)
        loose = [{"serial": k, "cells": ra[1:]} for k, ra in A.items()
                 if k in B and len(B[k]) == len(ra) and [to_int(x) for x in ra] == [to_int(x) for x in B[k]]]
        j = json.load(open(os.path.join(rd, f)))
        s = score_page(loose, policies(j["res"], TAU), j["res"]["ncols"])["kul"]
        for x in ("cells", "accepted", "wrong"): tot[x] += s[x]
        tot["rows_main_key"] += len(j["truth_rows"]); tot["rows_loose_key"] += len(loose)
    out[key] = tot
print(json.dumps(out))
