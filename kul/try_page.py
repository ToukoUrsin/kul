import sys, json, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
from kul.render import row_bands, band_image
img = Image.open(sys.argv[1]).convert("RGB")
if len(sys.argv) > 3 and sys.argv[3] == "bands":
    bands = row_bands(img)
    os.makedirs(sys.argv[2], exist_ok=True)
    for i, (y0, y1) in enumerate(bands):
        band_image(img, y0, y1).save(f"{sys.argv[2]}/band{i:02d}.png")
    print(json.dumps([[int(a),int(b)] for a,b in bands])); sys.exit()
t = time.time()
res = run_page(img)
res["page_read"].pop("rows", None)
for b in res["band_reads"]: b.pop("rows", None)
json.dump(res, open(sys.argv[2], "w"), default=str)
from collections import Counter
print("ncols", res["ncols"], "eqs", res["equations"], "calls", res["calls"], "wall", round(time.time()-t,1),
      Counter(c["status"] for r in res["rows"] for c in r["cells"]))
