"""Score Kul and its baselines against cell-level truth, from the same Patram reads."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kul.read import to_int
from kul.check import discover_row_equations
from kul.decide import align, decide_row, key_of, norm


def policies(res, tau):
    """{policy: {serial: {col: (value, status)}}} from one page result; baselines use the same reads."""
    ncols = res["ncols"]
    page_rows = res["page_read"]["rows"]
    band_rows = [r for b in res["band_reads"] for r in b["rows"]]
    out = {}

    def single(name, accept_fn):
        d = {}
        for r in page_rows:
            k = key_of(r)
            if not k or k in d:
                continue
            row = {}
            if len(r) == ncols:
                for j in range(1, ncols):
                    v = to_int(r[j][0]); v = v if v is not None else (norm(r[j][0]) or None)
                    row[j] = (v, "accept" if (v not in (None, "?") and accept_fn(r, j)) else "review")
            d[k] = row
        out[name] = d
    single("raw_patram", lambda r, j: True)
    single("patram_self_abstain", lambda r, j: "?" not in r[j][0])
    single("logprob_only", lambda r, j: r[j][1] >= tau)
    pool = [[to_int(c[0]) for c in r] for r in page_rows if len(r) == ncols]
    eqs1 = discover_row_equations(pool, min_share=0.35)
    d = {}
    for r in page_rows:
        k = key_of(r)
        if not k or k in d: continue
        cells = decide_row(r, None, eqs1, ncols, tau=tau, use_second=False) if len(r) == ncols else []
        d[k] = {c["col"]: (c.get("value"), c["status"]) for c in cells}
    out["sums_single_read"] = d
    d = {}
    for row in res["rows"]:
        k = row["key"]
        if k in d: continue
        d[k] = {c["col"]: (c.get("value"), c["status"]) for c in row["cells"]}
    out["kul"] = d
    return out


def _eq(v, t):
    if isinstance(t, int):
        return v == t
    return v is not None and norm(str(v)) == norm(str(t))


def score_page(truth_rows, pol, ncols, cells_out=None):
    """Numbers are compared in order within a row (text cells such as village names, and blank printed columns,
    are not scored). If a reader returned a different count of numbers for a row than the truth has, every number
    it accepted in that row counts as wrong (conservative)."""
    res = {}
    for name, d in pol.items():
        n = acc = wrong = rev = abst = 0
        for t in truth_rows:
            tn = [to_int(str(x)) for x in t["cells"]]
            tn = [x for x in tn if x is not None]
            row = d.get(norm(str(t["serial"])).lstrip("0") or "0", d.get(norm(str(t["serial"])), {}))
            pred = [(v, st) for j, (v, st) in sorted(row.items()) if isinstance(v, int) or (v is None and st == "abstain")]
            n += len(tn)
            if len(pred) != len(tn):
                a = sum(1 for v, st in pred if st in ("accept", "resolved") and isinstance(v, int))
                acc += a; wrong += a; abst += len(tn) - min(a, len(tn))
                if cells_out is not None and name == "kul" and a:
                    cells_out.append({"serial": t["serial"], "misaligned": True, "truth_n": len(tn), "pred_n": len(pred)})
                continue
            for (v, st), tv in zip(pred, tn):
                if st in ("accept", "resolved"):
                    acc += 1
                    w = v != tv; wrong += int(w)
                    if cells_out is not None and name == "kul" and w:
                        cells_out.append({"serial": t["serial"], "truth": tv, "got": v, "status": st})
                elif st == "review":
                    rev += 1
                else:
                    abst += 1
        res[name] = {"cells": n, "accepted": acc, "wrong": wrong, "review": rev, "abstain": abst}
    return res
