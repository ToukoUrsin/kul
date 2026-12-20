"""Paired bootstrap over pages: risk (wrong among accepted) of system A minus system B.
usage: compare.py A.json policyA B.json policyB"""
import json, random, sys
fa, pa, fb, pb = sys.argv[1:5]
A = {p["id"]: p["scores"][pa] for p in json.load(open(fa))["pages"] if "scores" in p}
B = {p["id"]: p["scores"][pb] for p in json.load(open(fb))["pages"] if "scores" in p}
ids = sorted(set(A) & set(B))
def stat(sample, D):
    acc = sum(D[i]["accepted"] for i in sample); w = sum(D[i]["wrong"] for i in sample); c = sum(D[i]["cells"] for i in sample)
    return (w / acc if acc else 0.0), (acc / c if c else 0.0)
rng = random.Random(0); diffs = []
for _ in range(5000):
    s = [ids[rng.randrange(len(ids))] for _ in ids]
    diffs.append(stat(s, A)[0] - stat(s, B)[0])
diffs.sort()
ra, ca = stat(ids, A); rb, cb = stat(ids, B)
print(json.dumps({"pages": len(ids), "A": {"risk": ra, "coverage": ca}, "B": {"risk": rb, "coverage": cb},
                  "risk_diff": ra - rb, "ci95": [diffs[125], diffs[4874]]}, indent=1))
