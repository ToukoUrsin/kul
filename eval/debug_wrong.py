import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
from kul.degrade import photocopy, forwarded_photo
from eval.score import policies, norm_key
idx = json.load(open(sys.argv[1])); pol_name = sys.argv[2]; fwd = "--forwarded" in sys.argv; lim = int(sys.argv[3])
from collections import Counter
why = Counter()
for p in idx[:lim]:
    img = Image.open(p["image"]).convert("RGB")
    if fwd: img = forwarded_photo(img, seed=sum(map(ord, p["id"])))
    res = run_page(img)
    pol = policies(res, -0.5)[pol_name]
    for t in p["truth_rows"]:
        row = pol.get(norm_key(t["serial"], t["ps"]), {})
        for i, tv in enumerate(t["nums"]):
            v, st = row.get(i + 2, (None, "abstain"))
            if st in ("accept", "resolved") and v != tv:
                print(p["id"], t["serial"], "col", i + 2, "of", res["ncols"], "truth", tv, "got", v, st, "eqs", res["equations"])
                why[(i + 2 == res["ncols"] - 1, st)] += 1
print(why)
