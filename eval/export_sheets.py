"""Run Kul on the showcase pages and write them for the web app (web/public/sheets/).
usage: export_sheets.py showcase.json   (list of {id, image, place, election, page, source_url, synthetic?, note?})"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
from kul.table import run_table
from kul.auto import web
from kul.read import read_header
from kul.degrade import forwarded_photo

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "public", "sheets")
os.makedirs(OUT, exist_ok=True)
items = json.load(open(sys.argv[1]))
ORDER = ["ls_1939", "cg23_005-09", "ls_3", "br25_100-15", "ls_12", "od24_120-03", "cg23_025-04", "k26_004-02"]
cards = []
for it in items:
    img = Image.open(os.path.join(os.environ.get("KUL_DATA", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), it["image"])).convert("RGB")
    if it.get("forwarded"):
        img = forwarded_photo(img, seed=sum(map(ord, it["id"])))
    if it.get("mode") == "table":          # Kul v4: a table with a Total row (kul/table.py)
        res = run_table(img); img = res.pop("image", img); res["mode"] = "table"
        w = web(res, img)
        img.save(os.path.join(OUT, it["id"] + ".jpg"), quality=82)
        th = img.copy(); th.thumbnail((640, 640)); th.save(os.path.join(OUT, it["id"] + "_t.jpg"), quality=78)
        sheet = {"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"], "page": it["page"], "source_url": it["source_url"],
                 "source_name": it.get("source_name", ""), "image": f"/sheets/{it['id']}.jpg", "width": img.width, "height": img.height, "ncols": res["ncols"],
                 "mode": "table", "equations": [], "bands": res["bands"], **w}
        if it.get("synthetic"): sheet["synthetic"] = it["synthetic"]
        json.dump(sheet, open(os.path.join(OUT, it["id"] + ".json"), "w"), ensure_ascii=False)
        cards.append({"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"], "thumb": f"/sheets/{it['id']}_t.jpg", "stats": w["stats"],
                      "off": len(w["findings"]), **({"synthetic": it["synthetic"]} if it.get("synthetic") else {})})
        print(it["id"], w["stats"], w["findings"], flush=True); continue
    res = run_page(img)
    img = res.pop("image", img)
    res["rows"] = [r for r in res["rows"] if any(isinstance(c.get("value"), int) for c in r["cells"])]   # a row nothing was read in is not a row
    try:
        hdr = read_header(img)
    except Exception:
        hdr = []
    headers = hdr if len(hdr) == res["ncols"] else None
    # web copy of the page image (the bands are in this image's pixel units)
    img.save(os.path.join(OUT, it["id"] + ".jpg"), quality=82)
    th = img.copy(); th.thumbnail((640, 640)); th.save(os.path.join(OUT, it["id"] + "_t.jpg"), quality=78)
    cells = [c for r in res["rows"] for c in r["cells"] if isinstance(c.get("value"), int) or c["status"] == "abstain"]
    cnt = lambda s: sum(1 for c in cells if c["status"] == s)
    stats = {"numbers": len(cells), "accept": cnt("accept"), "resolved": cnt("resolved"), "review": cnt("review"), "abstain": cnt("abstain")}
    # a plain-words reason for every row that needs a person
    def row_note(r):
        vals = {c["col"]: c.get("value") for c in r["cells"]}
        notes = []
        for t, s in res["equations"]:
            run = [vals.get(j) for j in range(s, t)]
            if all(isinstance(v, int) for v in run) and isinstance(vals.get(t), int):
                tot = sum(run)
                if tot != vals[t]:
                    notes.append({"target": t, "from": s, "to": t - 1, "sum": tot, "printed": vals[t]})
        differ = [{"col": c["col"], "reads": c.get("reads")} for c in r["cells"] if c.get("reads") and c["status"] == "review"]
        return {"sums": notes, "differ": differ}
    # where each row sits on the page: the evenly spaced ruled lines between rows (only when they account for every row)
    from kul.render import row_spans
    spans = row_spans(img, len(res["rows"]))
    placed = res["rows"]
    if not spans:   # a stray header line read as a row: place only the rows that are mostly numbers
        placed = [r for r in res["rows"] if sum(isinstance(c.get("value"), int) for c in r["cells"]) >= 0.5 * max(res["ncols"], 1)]
        spans = row_spans(img, len(placed))
    row_y = {r["key"]: [int(a), int(b)] for r, (a, b) in zip(placed, spans)} if spans else {}
    sheet = {"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"], "page": it["page"],
             "source_url": it["source_url"], "source_name": it.get("source_name", ""), "image": f"/sheets/{it['id']}.jpg",
             "width": img.width, "height": img.height, "ncols": res["ncols"], "headers": headers,
             "rows": [{"key": r["key"], "band": r.get("band"), "y": row_y.get(r["key"]), "note": row_note(r) if any(c["status"] == "review" for c in r["cells"]) else None, "cells": [{k: v for k, v in c.items() if k in ("col", "value", "status", "why", "reads")} for c in r["cells"]]} for r in res["rows"]],
             "bands": [[int(a), int(b)] for a, b in res["bands"]], "equations": res["equations"], "stats": stats}
    if it.get("synthetic"): sheet["synthetic"] = it["synthetic"]
    if it.get("note"): sheet["note"] = it["note"]
    json.dump(sheet, open(os.path.join(OUT, it["id"] + ".json"), "w"), ensure_ascii=False)
    cards.append({"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"],
                  "thumb": f"/sheets/{it['id']}_t.jpg", "stats": stats, **({"synthetic": it["synthetic"]} if it.get("synthetic") else {})})
    print(it["id"], stats, flush=True)
old = os.path.join(OUT, "index.json")
if len(sys.argv) > 2 and sys.argv[2] == "--add" and os.path.exists(old):      # keep the pages already exported
    cards += [c for c in json.load(open(old)) if c["id"] not in {x["id"] for x in cards}]
cards.sort(key=lambda c: ORDER.index(c["id"]) if c["id"] in ORDER else 99)
json.dump(cards, open(old, "w"), ensure_ascii=False, indent=1)
