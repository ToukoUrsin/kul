"""Second opinion, without any model, on every printed total Kul flags: the numbers the PDF's own text layer holds in that
column (by the table's cells, or by position on the page) are added up and compared with the printed total.
  python data/verify_totals.py LIST.json READS_DIR OUT.json     (LIST.json as in data/parliament.py; fetched PDFs needed)"""
import json, os, re, sys
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf
from kul import table as K


def flagged(o):
    pg = [[tuple(c) for c in r] for r in o["page_raw"]]
    if not pg:
        return None, [], []
    d = K.decide(pg, {int(i): [tuple(c) for c in r] for i, r in o["second"].items()}, o["ncols"])
    cols = [c for c in d["checks"] if c["kind"] == "col"]
    good = {c["target"][0] for c in cols if c["state"] == "exact"}
    return bool(good), [c for c in cols if c["state"] == "off" and c["target"][0] in good], pg


def by_position(page, total_text, rows_text):
    """Sum of the numbers standing in the same column as this printed total, from the text layer."""
    words = [w for w in page.get_text("words")]
    best = None
    for t in [w for w in words if w[4] == total_text]:
        cx0, cx1 = t[0], t[2]
        col = [w for w in words if (w[1] + w[3]) / 2 < t[1] and K.num(w[4]) is not None and min(w[2], cx1) - max(w[0], cx0) > 0.25 * min(w[2] - w[0], cx1 - cx0)]
        want = [K.num(x) for x in rows_text if K.num(x) is not None]
        col.sort(key=lambda w: w[1]); got = [K.num(w[4]) for w in col][-len(want):]      # headings (years) stand above the first row
        if best is None or sum(a == b for a, b in zip(got, want)) > best[2]:
            best = (sum(got, Decimal(0)), len(got), sum(a == b for a, b in zip(got, want)), len(want))
    return best


items = {f"{q['type'][0]}{q['no']}": q for q in json.load(open(sys.argv[1]))}
out, whole = [], 0
for f in sorted(os.listdir(sys.argv[2])):
    p = json.load(open(os.path.join(sys.argv[2], f))); o = p["res"]
    ok, off, pg = flagged(o); whole += bool(ok)
    key = [[((c or ""), 0.0) for c in r] for r in p["truth"] if not K.is_counter([c or "" for c in r])]      # the same check on the PDF's own table cells
    said = {(c["sum"], c["printed"]) for c in K.decide(key, {i: r for i, r in enumerate(key)}, len(key[0]))["checks"] if c["kind"] == "col" and c["state"] == "off"}
    for c in off:
        i, j = c["target"]; b = by_position(pymupdf.open(items[p["id"].rsplit("-", 1)[0]]["file"])[p["page"] - 1], pg[i][j][0], [r[j][0] for k, r in enumerate(pg) if k < i and not K.is_total(r)])
        cells = (c["sum"], c["printed"]) in said; where = b and K.show(b[0]) == c["sum"]      # by position first; where several tables or a "Rs." sign break that, the PDF's table cells
        out.append({"id": p["id"], "date": p["date"], "ministry": p["ministry"], "subject": " ".join(p["subject"].split()), "page": p["page"], "url": p["pdf_url"], "column": j,
                    "heading": (o["headers"] or [""] * o["ncols"])[j], "rows_add_up_to": c["sum"], "page_prints": c["printed"], "off": c["off"],
                    "text_layer_sum": c["sum"] if where or cells else K.show(b[0]) if b else None, "text_layer_added_by": "position" if where else "table cells" if cells else None, "confirmed": bool(where or cells)})
json.dump({"tables_with_a_closing_total": whole, "tables_flagged": len({x["id"] for x in out}), "totals_flagged": len(out), "totals_confirmed_by_text": sum(x["confirmed"] for x in out), "list": out},
          open(sys.argv[3], "w"), indent=1, ensure_ascii=False)
print(whole, "tables with a closing total;", len({x["id"] for x in out}), "flagged;", len(out), "totals;", sum(x["confirmed"] for x in out), "confirmed by the text layer")
for x in out: print(x["id"], x["heading"][:30], x["rows_add_up_to"], x["page_prints"], x["off"], "text:", x["text_layer_sum"], x["confirmed"])
