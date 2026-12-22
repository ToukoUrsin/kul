"""The Parliament set for numbers.json: Kul against Patram on 21.12.2026's tables, and the printed totals that do not add up.
"""
import json, os, random
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from eval.run_table import CUTS

NAMES = {"patram": "Patram 1.5, accept every number", "totals_one_read": "... + the printed totals (one read)", "kul": "Kul: two Patram reads + the printed totals"}


def tot(pages, pol):
    t = {"cells": 0, "accepted": 0, "wrong": 0}
    for p in pages:
        for k in t: t[k] += p["scores"][pol][k]
    return t


def share(t):
    return t["wrong"] / t["accepted"] if t["accepted"] else 0.0


def compare(pages, a, b, n=5000):
    rng = random.Random(0); d = []
    for _ in range(n):
        s = [pages[rng.randrange(len(pages))] for _ in pages]
        d.append(share(tot(s, a)) - share(tot(s, b)))
    d.sort()
    return {"diff": share(tot(pages, a)) - share(tot(pages, b)), "ci95": [d[int(0.025 * n)], d[int(0.975 * n) - 1]]}


def block(path):
    if not os.path.exists(path):
        return None
    allp = json.load(open(path))["pages"]; pages = [p for p in allp if "scores" in p]
    row = lambda pol, name: {"id": pol, "system": name, **tot(pages, pol), "accepted_share": tot(pages, pol)["accepted"] / tot(pages, pol)["cells"], "wrong_share": share(tot(pages, pol))}
    kul = row("kul", NAMES["kul"])
    cut = min(CUTS, key=lambda c: abs(row(f"conf@{c}", "")["accepted_share"] - kul["accepted_share"]))
    rows = [row("patram", NAMES["patram"]), row(f"conf@{cut}", f"... + its own confidence, at about Kul's coverage (cut {cut})"), row("totals_one_read", NAMES["totals_one_read"]), kul]
    best = min((row(f"conf@{c}", f"... + its own confidence, best cut for accuracy (cut {c})") for c in CUTS), key=lambda r: r["wrong_share"])
    if best["id"] != rows[1]["id"]: rows.insert(2, best)
    return {"pages": len(pages), "errors": len(allp) - len(pages), "rows": rows, "matched": {"cut": cut, **compare(pages, "kul", f"conf@{cut}")},
            "curve": [{"cut": c, **{k: row(f"conf@{c}", "")[k] for k in ("accepted_share", "wrong_share", "wrong")}} for c in CUTS]}


def flagged_totals():
    """Printed totals Kul flagged on the pages as published, each confirmed from the PDF's text (data/verify_totals.py)."""
    out = {}
    for k in ("dev", "21"):
        f = os.path.join(ROOT, "eval", "sets", f"parliament{'_dev' if k == 'dev' else k}_totals.json")
        if os.path.exists(f): out["august" if k == "dev" else "december"] = json.load(open(f))
    keys = ("tables_with_a_closing_total", "tables_flagged", "totals_flagged", "totals_confirmed_by_text")
    out["both"] = {k: sum(v[k] for v in out.values()) for k in keys}
    return out


def numbers():
    o = os.path.join(ROOT, "eval", "out")
    return {"published": block(os.path.join(o, "parliament21.json")), "photo": block(os.path.join(o, "parliament21_photo.json")), "dev_published": block(os.path.join(o, "parliament_dev.json")), "dev_photo": block(os.path.join(o, "parliament_dev_photo.json")), "totals": flagged_totals()}


if __name__ == "__main__":
    print(json.dumps(numbers(), indent=1, ensure_ascii=False))
