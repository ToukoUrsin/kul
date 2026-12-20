import json, sys
out = {"pages": []}
for f in sys.argv[2:]:
    out["pages"] += json.load(open(f))["pages"]
json.dump(out, open(sys.argv[1], "w"))
