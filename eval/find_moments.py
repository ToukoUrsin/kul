"""List real 'resolved' cells (the two reads differ on one number and only one makes the row add up) and rows the sums
send to a person, from cached Kul runs. For choosing the film's peak shot; prints page, row, column, reads, equation."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
for idx in sys.argv[1:]:
    for p in json.load(open(idx)):
        try:
            res = run_page(Image.open(p["image"]).convert("RGB"))
        except Exception as e:
            continue
        for r in res["rows"]:
            for c in r["cells"]:
                if c["status"] == "resolved":
                    vals = {x["col"]: x.get("value") for x in r["cells"]}
                    print(json.dumps({"page": p["id"], "row": r["key"], "col": c["col"], "reads": c.get("reads"), "value": c["value"],
                                      "eqs": res["equations"], "row_values": [vals.get(j) for j in range(1, res["ncols"])], "skew": res.get("skew"), "rotated": res.get("rotated")}, ensure_ascii=False), flush=True)
