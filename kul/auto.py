"""One page of any kind -> the right check. Patram itself says what the rows are (one short question); election sheets go
to the frozen Form 20 path (kul/pipeline.py), every other table to the column-total path (kul/table.py)."""
import re
import numpy as np
from .patram_client import ask
from .pipeline import run_page
from .render import _dark_rows
from .read import read_raw
from .table import run_table, TOTAL

KIND_PROMPT = ("Look at the main table on this page. What does each row stand for? Answer with exactly one of these: "
               "polling stations / something else / no table")


def ruled(img):
    return len(_dark_rows(np.asarray(img.convert("L")), 0.4))


def kind(img):
    small = img.copy(); small.thumbnail((1400, 1400))
    a = ask(KIND_PROMPT, [small], max_tokens=12)["text"].lower()
    return "form20" if "polling" in a else "none" if "no table" in a else "table"


def name_columns(img, res):
    """Patram's table drops the wider heading above a group ("Fatalities" over 2021..2026). When headings repeat, ask for both,
    and keep the answer only when it still ends in the headings already read. Names only; no number depends on it."""
    heads = res.get("headers")
    if not heads or len(set(heads)) == len(heads):
        return
    n = len(heads)
    r = read_raw(img, f"List the column headings of the table on this page, left to right, exactly {n} lines, one heading per line. "
                      "When a heading stands under a wider heading, write both, like this: Wider heading: heading. Only the headings.", max_tokens=500)
    got = [re.sub(r"^\s*(\d+[.)]|[-*])\s+", "", l).strip() for l in r["text"].splitlines() if l.strip()]
    if len(got) == n and all(h.lower() in g.lower() for h, g in zip(heads, got)):
        res["headers"] = got
    else:
        res["headers"] = [h if heads.count(h) == 1 else f"{h} (column {j + 1})" for j, h in enumerate(heads)]


def share(res):
    c = [x for r in res["rows"] for x in r["cells"] if x["status"] != "text"]
    return sum(x["status"] in ("accept", "resolved") for x in c), len(c)


def read_any(img, workers=6):
    """Returns the page result with "mode": form20, table or none."""
    k = kind(img)
    if k == "none" and ruled(img) < 5:
        return {"mode": "none", "image": img, "rows": [], "equations": [], "bands": [], "ncols": 0, "calls": 1}
    if k == "form20":
        res = run_page(img, workers=workers); res["mode"] = "form20"
        good, n = share(res)
        if good >= 0.2 * max(n, 1) and good:
            return res
        alt = run_table(img, workers=workers)          # numbered some other way: let the column totals try
        return alt if share(alt)[0] > good else res
    res = run_table(img, workers=workers)
    if not res["rows"]:
        for ang in (90, 270):                          # filed sideways
            r2 = run_table(img.rotate(ang, expand=True, fillcolor="white"), workers=workers)
            if r2["rows"]:
                return r2
    return res


def findings(res):
    """Printed totals of a table-mode page that its own rows do not add up to, in plain numbers."""
    out = []
    if res.get("mode") != "table":
        return out
    rows = res["rows"]; at = {r["i"]: r for r in rows}
    for c in res["checks"]:
        if c["state"] != "off":
            continue
        i, j = c["target"]
        cells = [x for r in rows for x in r["cells"] if x["col"] == j] if c["kind"] == "col" else at[i]["cells"]
        once = sum(x.get("why") == "only one read has this number" for x in cells)
        differ = any(x.get("reads") for x in cells)
        whole = any(k["kind"] == "col" and k["state"] == "exact" for k in res["checks"])     # another total closes: no row is missing
        twice = whole and all(not x.get("reads") and x.get("why") != "only one read has this number" for x in cells if x["status"] != "text")
        head = (res.get("headers") or [])
        out.append({"kind": c["kind"], "col": j, "row": at[i]["key"], "name": head[j] if j < len(head) else "", "sum": c["sum"], "printed": c["printed"],
                    "off": c["off"], "same_twice": twice, "read_once": once if whole and not differ else None, "differ": differ or once > 0,
                    "cut": c["kind"] == "col" and not whole,      # no column total on the page closes: some rows may stand on another page
                    "suspects": [at[a]["key"] for a in dict.fromkeys(a for a, b in c.get("suspects", [])) if a in at]})
    return out


def web(res, img):
    """What the web app needs from a table-mode page: rows with their place on the scan, findings, counts."""
    from .render import row_spans
    name_columns(img, res)
    rows = [r for r in res["rows"] if any(c["status"] != "text" for c in r["cells"])]
    spans = row_spans(img, len(rows)) or [None] * len(rows)
    out = []
    for r, sp in zip(rows, spans):
        cells = [{k: c[k] for k in ("col", "value", "status", "why", "reads") if k in c} for c in r["cells"]]
        first = next((c for c in r["cells"] if c["status"] == "review"), None)
        out.append({"key": r["key"], "band": r.get("band"), "y": [int(sp[0]), int(sp[1])] if sp else None, "total": r["total"], "cells": cells,
                    "note": {"sums": [], "differ": [{"col": c["col"], "reads": c["reads"]} for c in r["cells"] if c.get("reads") and c["status"] == "review"],
                             "why": first["why"] if first else None}})
    cells = [c for r in out for c in r["cells"] if c["status"] != "text"]
    cnt = lambda s: sum(c["status"] == s for c in cells)
    return {"rows": out, "findings": findings(res), "headers": res.get("headers"),
            "stats": {"numbers": len(cells), "accept": cnt("accept"), "resolved": cnt("resolved"), "review": cnt("review"), "abstain": cnt("abstain")}}


def pick_page(doc):
    """The page of a PDF to read (0-based): the first whose ruled table has a Total row, else the one with the most ruled rows."""
    from PIL import Image
    import io
    best = (0, 0)
    for i in range(min(doc.page_count, 25)):
        n = 0
        try:
            for t in doc[i].find_tables(strategy="lines").tables:
                rows = t.extract()
                if len(rows) >= 5 and any(c and TOTAL.search(c) for r in rows[1:] for c in r[:3]):
                    return i
                n = max(n, len(rows))
        except Exception:
            pass
        if not n and len(doc[i].get_text().strip()) < 40:      # a scanned page: count the ruled lines in the picture
            g = np.asarray(Image.open(io.BytesIO(doc[i].get_pixmap(dpi=120).tobytes("png"))).convert("L"))
            n = len(_dark_rows(np.where(g < 175, 0, 255), 0.4))
        if n > best[0]:
            best = (n, i)
    return best[1] if best[0] >= 5 else 0
