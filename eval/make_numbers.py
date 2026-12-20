"""Collect every number shown anywhere (app, README, write-up, film) into numbers.json, from the eval outputs.
usage: python eval/numbers.py  -> numbers.json and web/public/numbers.json"""
import json, os, random, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "eval", "out")

SETS = [  # (label shown, file, extra baseline file or None)
    ("Real scanned sheets (Chhattisgarh 2023, Bihar 2025, Odisha 2024): 28 pages", "scans_v1.json", "scans_v1_qwen.json"),
    ("Born-digital sheets (Kerala 2026)", "kerala26_clean.json", None),
    ("Born-digital sheets photographed and forwarded (Kerala 2021, synthetic damage)", "kerala21_forwarded.json", None),
]
NAMES = {"raw_patram": "Patram 1.5, read once, accept everything", "patram_self_abstain": "Patram 1.5, read once, its own 'unclear' marks",
         "logprob_only": "Patram 1.5, read once, its own confidence", "sums_single_read": "Patram 1.5, read once + the sheet's sums",
         "kul": "Kul: Patram 1.5 read twice + the sheet's sums"}


def totals(pages, pol):
    t = {"cells": 0, "accepted": 0, "wrong": 0, "review": 0}
    for p in pages:
        s = p.get("scores", {}).get(pol)
        if s:
            for k in t: t[k] += s[k]
    return t


def boot_ci(pages, pol, stat, n=2000, seed=0):
    rng = random.Random(seed); vals = []
    for _ in range(n):
        smp = [pages[rng.randrange(len(pages))] for _ in pages]
        vals.append(stat(totals(smp, pol)))
    vals.sort(); return [vals[int(0.025 * n)], vals[int(0.975 * n) - 1]]


risk = lambda t: t["wrong"] / t["accepted"] if t["accepted"] else 0.0
cov = lambda t: t["accepted"] / t["cells"] if t["cells"] else 0.0

rows, detail = [], {}
for label, f, qf in SETS:
    path = os.path.join(OUT, f)
    if not os.path.exists(path):
        continue
    d = json.load(open(path)); pages = [p for p in d["pages"] if "scores" in p]
    detail[label] = {"pages": len(pages), "file": "eval/out/" + f}
    for pol, name in NAMES.items():
        t = totals(pages, pol)
        rows.append({"set": label, "system": name, "policy": pol, **t,
                     "risk_ci": boot_ci(pages, pol, risk), "coverage_ci": boot_ci(pages, pol, cov)})
    if qf and os.path.exists(os.path.join(OUT, qf)):
        q = [p for p in json.load(open(os.path.join(OUT, qf)))["pages"] if "scores" in p]
        for pol, name in (("raw_patram", "Qwen2.5-VL-7B, read once, accept everything"), ("kul", "Qwen2.5-VL-7B read twice + the same sums")):
            t = totals(q, pol)
            rows.append({"set": label, "system": name, "policy": "qwen_" + pol, **t, "risk_ci": boot_ci(q, pol, risk), "coverage_ci": boot_ci(q, pol, cov)})
commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
out = {"generated": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "commit": commit, "rows": rows, "sets": detail,
       "notes": ["Wrong among accepted = numbers Kul (or a baseline) accepted that differ from the answer key. Brackets in numbers.json give 95% bootstrap intervals over pages.",
                 "Answer keys: Kerala from the PDF text layer; scanned pages from two independent transcriptions that agree (eval/labels/scans).",
                 "The forwarded-photo set is real Kerala sheets with synthetic damage (half resolution, blur, noise, JPEG quality 20)."]}
json.dump(out, open(os.path.join(ROOT, "numbers.json"), "w"), indent=1)
os.makedirs(os.path.join(ROOT, "web", "public"), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, "web", "public", "numbers.json"), "w"))
for r in rows:
    print(f"{r['set'][:40]:40s} {r['system'][:48]:48s} acc {cov(r):6.1%} wrong {risk(r):7.3%} ({r['wrong']}) ci {['%.3f%%' % (100 * x) for x in r['risk_ci']]}")
