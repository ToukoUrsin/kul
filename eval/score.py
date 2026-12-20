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
    for t2 in (-0.001, -0.01, -0.03, -0.1, -0.3, -1.0, -3.0):
        single(f"logprob@{t2}", lambda r, j, t2=t2: r[j][1] >= t2)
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
    # variants of the same Kul decisions with a confidence cut on top (for the risk-coverage frontier)
    for t2 in (-0.001, -0.01, -0.03, -0.1):
        d2 = {}
        for row in res["rows"]:
            k = row["key"]
            if k in d2: continue
            d2[k] = {c["col"]: (c.get("value"), c["status"] if c["status"] not in ("accept", "resolved") or c.get("lp", 0) >= t2 else "review") for c in row["cells"]}
        out[f"kul@{t2}"] = d2
    return out


def _eq(v, t):
    if isinstance(t, int):
        return v == t
    return v is not None and norm(str(v)) == norm(str(t))


def _align(tn, pred):
    """Global alignment of the truth numbers with the predicted cells of one row (Needleman-Wunsch).
    Returns pairs (truth or None, pred or None). Matching equal numbers is preferred; a gap means a number one side
    does not have (a dropped or an invented cell)."""
    n, m = len(tn), len(pred)
    INF = 10 ** 9
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1): D[i][0] = i
    for j in range(1, m + 1): D[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sub = 0 if pred[j - 1][0] == tn[i - 1] else 1
            D[i][j] = min(D[i - 1][j - 1] + sub, D[i - 1][j] + 1, D[i][j - 1] + 1)
    i, j, out = n, m, []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (0 if pred[j - 1][0] == tn[i - 1] else 1):
            out.append((tn[i - 1], pred[j - 1])); i -= 1; j -= 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            out.append((tn[i - 1], None)); i -= 1
        else:
            out.append((None, pred[j - 1])); j -= 1
    return out[::-1]


def score_page(truth_rows, pol, ncols, cells_out=None):
    """Numbers are compared within a row after aligning the truth's numbers with the reader's cells (text cells such
    as village names and blank printed columns are not in the truth). A cell the reader accepted that has no number
    in the truth (an invented cell) counts as a wrong accepted number; a truth number the reader did not give counts
    as not accepted."""
    res = {}
    for name, d in pol.items():
        n = acc = wrong = rev = abst = 0
        for t in truth_rows:
            tn = [to_int(str(x)) for x in t["cells"]]
            tn = [x for x in tn if x is not None]
            row = d.get(norm(str(t["serial"])).lstrip("0") or "0", d.get(norm(str(t["serial"])), {}))
            pred = [(v, st) for j, (v, st) in sorted(row.items()) if isinstance(v, int) or st == "abstain"]
            if len(pred) > 3 * len(tn) + 10:
                pred = [(None, "abstain")] * len(tn)  # a runaway read: nothing usable
            n += len(tn)
            for tv, p in _align(tn, pred):
                if p is None:
                    abst += 1; continue
                v, st = p
                if st in ("accept", "resolved"):
                    acc += 1
                    w = tv is None or v != tv; wrong += int(w)
                    if tv is None: n += 1  # an invented number counts as a cell
                    if cells_out is not None and name == "kul" and w:
                        cells_out.append({"serial": t["serial"], "truth": tv, "got": v, "status": st})
                elif tv is None:
                    continue
                elif st == "review":
                    rev += 1
                else:
                    abst += 1
        res[name] = {"cells": n, "accepted": acc, "wrong": wrong, "review": rev, "abstain": abst}
    return res
