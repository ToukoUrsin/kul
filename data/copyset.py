"""Stress set with an answer key no person or model wrote: Kerala 2021 born-digital Form 20 pages (the PDF's own text
layer is the key, data/kerala.py), 50 assembly constituencies not used anywhere else, page 2 of each, which eval/run.py
then photocopies three times (kul/degrade.py) and turns by up to 3 degrees.
  python data/copyset.py OUT_DIR"""
import json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kerala
USED = {1, 4, 6, 9, 19, 30, 43, 47, 48, 53, 55, 56, 61, 73, 75, 89, 95, 97, 99, 102, 108, 118, 119, 120, 122, 123, 130, 132, 135, 139}
out = sys.argv[1]
acs = sorted(random.Random(2027).sample([a for a in range(1, 141) if a not in USED], 50))
kerala.PFX = "k21"
idx = [p for p in kerala.build(acs, out, max_pages=2) if p["page"] == 2]
json.dump(idx, open(os.path.join(out, "index.json"), "w"))
print(len(idx), "pages", sum(len(p["truth_rows"]) for p in idx), "truth rows", acs)
