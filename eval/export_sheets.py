"""Run Kul on the showcase pages and write them for the web app (web/public/sheets/).
usage: export_sheets.py showcase.json   (list of {id, image, place, election, page, source_url, synthetic?, note?})"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
from kul.read import read_header
from kul.degrade import forwarded_photo

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "public", "sheets")
os.makedirs(OUT, exist_ok=True)
items = json.load(open(sys.argv[1]))
cards = []
for it in items:
    img = Image.open(it["image"]).convert("RGB")
    if it.get("forwarded"):
        img = forwarded_photo(img, seed=sum(map(ord, it["id"])))
    res = run_page(img)
    img = res.pop("image", img)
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
    sheet = {"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"], "page": it["page"],
             "source_url": it["source_url"], "source_name": it.get("source_name", ""), "image": f"/sheets/{it['id']}.jpg",
             "width": img.width, "height": img.height, "ncols": res["ncols"], "headers": headers,
             "rows": [{"key": r["key"], "band": r.get("band"), "cells": [{k: v for k, v in c.items() if k in ("col", "value", "status", "why", "reads")} for c in r["cells"]]} for r in res["rows"]],
             "bands": [[int(a), int(b)] for a, b in res["bands"]], "equations": res["equations"], "stats": stats}
    if it.get("synthetic"): sheet["synthetic"] = it["synthetic"]
    if it.get("note"): sheet["note"] = it["note"]
    json.dump(sheet, open(os.path.join(OUT, it["id"] + ".json"), "w"), ensure_ascii=False)
    cards.append({"id": it["id"], "title": it["place"], "place": it["place"], "election": it["election"],
                  "thumb": f"/sheets/{it['id']}_t.jpg", "stats": stats, **({"synthetic": it["synthetic"]} if it.get("synthetic") else {})})
    print(it["id"], stats, flush=True)
json.dump(cards, open(os.path.join(OUT, "index.json"), "w"), ensure_ascii=False, indent=1)
