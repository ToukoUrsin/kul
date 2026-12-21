"""Run Kul + baselines on a labelled set and print a results table.
  python eval/run.py --index data/kerala/index.json --degrade 0 --out eval/out/kerala_clean.json [--limit N] [--tau -0.5]
Patram reads are cached in eval/cache (re-scoring needs no GPU)."""
import argparse, json, os, sys, random
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from kul.pipeline import run_page
from kul.degrade import photocopy, forwarded_photo
from kul.decide import TAU
from eval.score import policies, score_page

ap = argparse.ArgumentParser()
ap.add_argument("--index", required=True); ap.add_argument("--degrade", type=int, default=0); ap.add_argument("--forwarded", action="store_true")
ap.add_argument("--tilt", type=float, default=0.0, help="after the photocopy chain, turn the page by a seeded angle in [-tilt, +tilt] degrees (a crooked copy)")
ap.add_argument("--out", required=True); ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--tau", type=float, default=TAU); ap.add_argument("--pages", default="")
ap.add_argument("--workers", type=int, default=3)
ap.add_argument("--as-given", action="store_true", help="no straightening or turning: the page exactly as published")
ap.add_argument("--dump", default="", help="folder to store every page's Patram reads and Kul decisions (re-scoring needs no GPU)")
a = ap.parse_args()
idx = json.load(open(a.index))
if a.pages:
    keep = set(a.pages.split(",")); idx = [p for p in idx if p["id"] in keep]
if a.limit:
    idx = idx[: a.limit]


def one(p):
    img = Image.open(p["image"]).convert("RGB")
    if a.degrade:
        img = photocopy(img, a.degrade, seed=sum(map(ord, p["id"])))
    if a.tilt:
        rnd = random.Random(sum(map(ord, p["id"])) + 1)
        img = img.rotate(rnd.uniform(-a.tilt, a.tilt), resample=Image.BICUBIC, expand=True, fillcolor="white")
    if a.forwarded:
        img = forwarded_photo(img, seed=sum(map(ord, p["id"])))
    try:
        res = run_page(img, tau=a.tau, straighten=not a.as_given, orient=not a.as_given)
        res.pop("image", None)
    except Exception as e:
        return {"id": p["id"], "error": str(e)[:300]}
    if a.dump:
        os.makedirs(a.dump, exist_ok=True)
        json.dump({"id": p["id"], "truth_rows": p["truth_rows"], "res": res}, open(os.path.join(a.dump, p["id"] + ".json"), "w"), default=lambda v: v.item() if hasattr(v, "item") else str(v))
    pol = policies(res, a.tau)
    wrong = []
    sc = score_page(p["truth_rows"], pol, res["ncols"], wrong)
    return {"id": p["id"], "ncols": res["ncols"], "equations": res["equations"], "calls": res["calls"],
            "gpu_seconds_serial": res["gpu_seconds_serial"], "scores": sc, "kul_wrong": wrong}


with ThreadPoolExecutor(a.workers) as ex:
    pages = list(ex.map(one, idx))
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
json.dump({"index": a.index, "degrade": a.degrade, "forwarded": a.forwarded, "tau": a.tau, "pages": pages}, open(a.out, "w"), indent=1)
tot = {}
for p in pages:
    for k, v in p.get("scores", {}).items():
        t = tot.setdefault(k, {"cells": 0, "accepted": 0, "wrong": 0, "review": 0, "abstain": 0})
        for kk in t: t[kk] += v[kk]
print(f"{len(pages)} pages, errors: {sum(1 for p in pages if 'error' in p)}")
for k, t in tot.items():
    cov = t["accepted"] / max(t["cells"], 1); risk = t["wrong"] / max(t["accepted"], 1)
    print(f"{k:22s} cells {t['cells']:6d}  accepted {cov:6.1%}  wrong among accepted {risk:7.3%} ({t['wrong']})  review {t['review']}  abstain {t['abstain']}")
