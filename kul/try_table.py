"""python -m kul.try_table page.png [out.json]: one page through Kul's table path (needs PATRAM_URL)."""
import json, sys
from collections import Counter
from PIL import Image
from .auto import findings, read_any
res = read_any(Image.open(sys.argv[1]).convert("RGB"))
res.pop("image", None)
print(res["mode"], "calls", res["calls"], Counter(c["status"] for r in res["rows"] for c in r["cells"]))
for f in findings(res):
    print(f"{f['name'] or 'column %d' % (f['col'] + 1)}: the rows add up to {f['sum']}, the page prints {f['printed']} (off by {f['off']})")
if len(sys.argv) > 2:
    json.dump(res, open(sys.argv[2], "w"), default=str)
